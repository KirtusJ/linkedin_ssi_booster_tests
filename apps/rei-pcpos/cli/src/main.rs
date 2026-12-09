//! Host companion; all preparation logic lives in the same no_std guest core.
use rei_pattern_core::{self as rei, DEFAULT_BPM, DEFAULT_MOOD_ID};
use std::fmt::Write as _;
use std::io::{self, Write as _};

const HELP: &str = "Rei Pattern Workbench — host companion\n\
Usage:\n\
  rei-pcpos list\n\
  rei-pcpos moods\n\
  rei-pcpos show <template-id|zero-based-index> [options]\n\
  rei-pcpos match <quoted-concept> [options]\n\
Options:\n\
  --bpm <60..200>        Explicit tempo (default 142)\n\
  --mood <mood-id>       Mood metadata (default relentless_driving)\n\
  --mood-bpm             Use the selected mood's upstream midpoint\n\
  --format <text|json>   Output format (default text)\n\
  --output <new-path>    Export to a new file; refuses to overwrite\n\
\n\
Patterns use Rei's original defaults. This is offline preparation, without\n\
Ollama, Suno submission, factual validation, or audio execution.\n\
Source data: Shawn Jackson Dyck, MIT; see core/UPSTREAM_LICENSE.\n";

#[derive(Debug, PartialEq, Eq)]
enum Command {
    Help,
    List,
    Moods,
    Prepare(Options),
}

#[derive(Debug, PartialEq, Eq)]
struct Options {
    index: usize,
    concept: Option<String>,
    bpm: u16,
    mood: String,
    json: bool,
    output: Option<String>,
}

fn parse(args: &[String]) -> Result<Command, String> {
    let Some(first) = args.first() else { return Ok(Command::Help); };
    if matches!(first.as_str(), "--help" | "-h" | "help") {
        return if args.len() == 1 { Ok(Command::Help) } else { Err("help accepts no other arguments".into()) };
    }
    if matches!(first.as_str(), "list" | "moods") {
        if args.len() != 1 { return Err(format!("{first} accepts no options")); }
        return Ok(if first == "list" { Command::List } else { Command::Moods });
    }
    if first != "show" && first != "match" {
        return Err(format!("unknown command: {first}"));
    }
    let value = args.get(1).ok_or_else(|| format!("{first} requires a template ID/index or quoted concept"))?;
    let (index, concept) = if first == "show" {
        let index = value.parse::<usize>().ok().filter(|i| *i < rei::templates().len())
            .or_else(|| rei::template_index(value))
            .ok_or_else(|| format!("unknown template: {value}"))?;
        (index, None)
    } else {
        let matched = rei::match_concept(value).ok_or_else(|| "no template matches the supplied concept".to_string())?;
        (matched.index, Some(value.clone()))
    };
    let mut result = Options { index, concept, bpm: DEFAULT_BPM, mood: DEFAULT_MOOD_ID.into(), json: false, output: None };
    let mut seen = Vec::new();
    let mut mood_bpm = false;
    let mut position = 2;
    while position < args.len() {
        let option = args[position].as_str();
        if seen.contains(&option) { return Err(format!("duplicate option: {option}")); }
        seen.push(option);
        if option == "--mood-bpm" {
            mood_bpm = true;
            position += 1;
            continue;
        }
        if !matches!(option, "--bpm" | "--mood" | "--format" | "--output") {
            return Err(format!("unknown option: {option}"));
        }
        let value = args.get(position + 1).ok_or_else(|| format!("missing value for {option}"))?;
        match option {
            "--bpm" => {
                result.bpm = value.parse::<u16>().map_err(|_| "BPM must be an integer between 60 and 200".to_string())?;
                if !(rei::MIN_BPM..=rei::MAX_BPM).contains(&result.bpm) {
                    return Err("BPM must be between 60 and 200 inclusive".into());
                }
            }
            "--mood" => result.mood = value.clone(),
            "--format" => match value.as_str() {
                "json" => result.json = true,
                "text" => result.json = false,
                _ => return Err("format must be text or json".into()),
            },
            "--output" => {
                if value.is_empty() { return Err("output path cannot be empty".into()); }
                result.output = Some(value.clone());
            }
            _ => unreachable!(),
        }
        position += 2;
    }
    let mood = rei::mood_by_id(&result.mood).ok_or_else(|| format!("unknown mood: {}", result.mood))?;
    if mood_bpm {
        if seen.contains(&"--bpm") { return Err("--mood-bpm and --bpm are mutually exclusive".into()); }
        result.bpm = mood.default_bpm;
    }
    Ok(Command::Prepare(result))
}

fn json_string(value: &str) -> String {
    let mut out = String::with_capacity(value.len() + 2);
    out.push('"');
    for character in value.chars() {
        match character {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            ch if ch < '\u{20}' => { write!(out, "\\u{:04x}", ch as u32).unwrap(); }
            ch => out.push(ch),
        }
    }
    out.push('"');
    out
}

fn prepared(options: &Options) -> Result<String, String> {
    let mut code = String::new();
    rei::render(options.index, options.bpm, &options.mood, &mut code).map_err(|e| e.to_string())?;
    if !options.json { return Ok(code); }
    let template = &rei::templates()[options.index];
    let concept = options.concept.as_deref().map(json_string).unwrap_or_else(|| "null".into());
    Ok(format!(
        "{{\n  \"schema\": \"rei-pcpos-pattern/v1\",\n  \"state\": \"prepared\",\n  \"title\": {},\n  \"template_used\": {},\n  \"concept\": {},\n  \"bpm\": {},\n  \"beats_per_cycle\": 4,\n  \"mood\": {},\n  \"strudel_code\": {},\n  \"upstream_revision\": {},\n  \"upstream_patterns_sha256\": {},\n  \"evidence_ids\": [],\n  \"executed\": false,\n  \"execution_status\": null,\n  \"llm_used\": false,\n  \"audio_played\": false\n}}\n",
        json_string(template.name), json_string(template.id), concept, options.bpm,
        json_string(&options.mood), json_string(&code), json_string(rei::UPSTREAM_REVISION),
        json_string(rei::PATTERNS_SHA256)
    ))
}

fn write_new_file(path: &str, bytes: &[u8]) -> io::Result<()> {
    // Explicit path only, with create_new to prevent accidental overwrite.
    let mut file = std::fs::OpenOptions::new().write(true).create_new(true).open(path)?;
    if let Err(error) = file.write_all(bytes).and_then(|()| file.sync_all()) {
        drop(file);
        // This call created the file. Do not leave an incomplete export behind.
        let _ = std::fs::remove_file(path);
        return Err(error);
    }
    Ok(())
}

fn run() -> Result<(), String> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match parse(&args)? {
        Command::Help => print!("{HELP}"),
        Command::List => {
            println!("index\ttemplate_id\tname");
            for (index, template) in rei::templates().iter().enumerate() {
                println!("{}\t{}\t{}", index, template.id, template.name);
            }
        }
        Command::Moods => {
            println!("mood\tsuggested_bpm\tmidpoint");
            for mood in rei::moods() {
                println!("{}\t{}..{}\t{}", mood.id, mood.min_bpm, mood.max_bpm, mood.default_bpm);
            }
        }
        Command::Prepare(options) => {
            let text = prepared(&options)?;
            if let Some(path) = options.output {
                write_new_file(&path, text.as_bytes()).map_err(|error| format!("cannot export to {path}: {error}"))?;
                eprintln!("Prepared pattern exported to {path}; audio was not executed.");
            } else {
                io::stdout().lock().write_all(text.as_bytes()).map_err(|e| e.to_string())?;
            }
        }
    }
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("rei-pcpos: {error}");
        std::process::exit(2);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn argv(args: &[&str]) -> Vec<String> { args.iter().map(|s| s.to_string()).collect() }

    #[test]
    fn explicit_export_and_mood_midpoint_parse() {
        let Command::Prepare(options) = parse(&argv(&["show", "state_machine_01", "--mood", "chaotic_glitch", "--mood-bpm", "--format", "json", "--output", "new.json"])).unwrap() else { panic!() };
        assert_eq!(options.bpm, 164);
        assert_eq!(options.output.as_deref(), Some("new.json"));
        assert!(options.json);
    }

    #[test]
    fn rejects_invalid_export_before_writing() {
        for arguments in [
            argv(&["show", "0", "--bpm", "201"]),
            argv(&["show", "0", "--bpm", "120", "--bpm", "121"]),
            argv(&["show", "0", "--mood-bpm", "--bpm", "120"]),
            argv(&["show", "0", "--mood", "unknown"]),
            argv(&["show", "0", "--output"]),
            argv(&["match", "   "]),
            argv(&["show", "15"]),
        ] { assert!(parse(&arguments).is_err(), "{arguments:?}"); }
    }

    #[test]
    fn json_escaping_preserves_quotes_controls_and_unicode() {
        assert_eq!(json_string("a\"b\\c\n\t\u{1}東"), "\"a\\\"b\\\\c\\n\\t\\u0001東\"");
    }

    #[test]
    fn prepared_json_explicitly_withholds_execution() {
        let Command::Prepare(options) = parse(&argv(&["match", "FSM", "--format", "json"])).unwrap() else { panic!() };
        let output = prepared(&options).unwrap();
        assert!(output.contains("\"template_used\": \"state_machine_01\""));
        assert!(output.contains("\"executed\": false"));
        assert!(output.contains("\"evidence_ids\": []"));
        assert!(output.contains("setcpm(142 / 4);"));
    }

    #[test]
    fn export_does_not_overwrite_an_existing_file() {
        let path = std::env::temp_dir().join(format!("rei-pcpos-cli-test-{}.txt", std::process::id()));
        let path_text = path.to_str().unwrap();
        let _ = std::fs::remove_file(&path);
        write_new_file(path_text, b"first").unwrap();
        assert_eq!(write_new_file(path_text, b"second").unwrap_err().kind(), io::ErrorKind::AlreadyExists);
        assert_eq!(std::fs::read(&path).unwrap(), b"first");
        std::fs::remove_file(path).unwrap();
    }
}

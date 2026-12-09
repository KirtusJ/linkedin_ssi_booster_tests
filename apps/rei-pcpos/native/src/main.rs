//! Rei Pattern Workbench: a native, offline Rust application for PCP OS.
#![no_std]
#![no_main]

mod canvas;

use core::fmt::{self, Write};
use canvas::Canvas;
use pcp_game_guest::{Display, entry, exit, load, log, save, sleep_us};
use rei_pattern_core::{templates, moods, match_concept, render, DEFAULT_BPM, DEFAULT_MOOD_ID};

entry!(rei_main);

const BG: u32 = 0x0b1018;
const PANEL: u32 = 0x121b28;
const CODE: u32 = 0x0c1420;
const LINE: u32 = 0x29384a;
const TEXT: u32 = 0xe8edf4;
const MUTED: u32 = 0x91a5ba;
const CYAN: u32 = 0x5ce1d0;
const ROSE: u32 = 0xf79ab6;
const GOLD: u32 = 0xecc78c;
const EXPORT_TEMP: &[u8] = b"rei-export.tmp\0";
const EXPORT_PATH: &[u8] = b"rei-export.strudel\0";

struct Buffer<const N: usize> { bytes: [u8; N], len: usize }
impl<const N: usize> Buffer<N> {
    const fn new() -> Self { Self { bytes: [0; N], len: 0 } }
    fn as_str(&self) -> &str { core::str::from_utf8(&self.bytes[..self.len]).unwrap_or("") }
    fn clear(&mut self) { self.len = 0; }
    fn pop(&mut self) { if self.len > 0 { self.len -= 1; } }
}
impl<const N: usize> Write for Buffer<N> {
    fn write_str(&mut self, value: &str) -> fmt::Result {
        if value.len() > N - self.len { return Err(fmt::Error); }
        self.bytes[self.len..self.len + value.len()].copy_from_slice(value.as_bytes());
        self.len += value.len();
        Ok(())
    }
}

struct App {
    selected: usize,
    bpm: u16,
    mood: usize,
    searching: bool,
    sources: bool,
    scroll: usize,
    query: Buffer<80>,
    pattern: Buffer<4096>,
    valid: bool,
    status: &'static str,
}

impl App {
    fn new() -> Self {
        Self {
            selected: match_concept("state machine").map(|m| m.index).unwrap_or(0),
            bpm: DEFAULT_BPM,
            mood: moods().iter().position(|m| m.id == DEFAULT_MOOD_ID).unwrap_or(0),
            searching: false,
            sources: false,
            scroll: 0,
            query: Buffer::new(),
            pattern: Buffer::new(),
            valid: false,
            status: "Pattern prepared from Rei's recorded defaults.",
        }
    }

    fn prepare(&mut self) {
        self.scroll = 0;
        self.pattern.clear();
        self.valid = false;
        if render(self.selected, self.bpm, moods()[self.mood].id, &mut self.pattern).is_err() {
            self.pattern.clear();
            let _ = self.pattern.write_str("Pattern preparation failed. No output was exported.");
            self.status = "Preparation failed.";
        } else {
            self.valid = true;
        }
    }

    fn record(&self, action: &str) {
        let mut message = Buffer::<256>::new();
        let _ = writeln!(message, "REI_ACTION {} template={} bpm={} mood={}",
            action, templates()[self.selected].id, self.bpm, moods()[self.mood].id);
        log(message.as_str().as_bytes());
    }

    fn export(&mut self) {
        if !self.valid {
            self.status = "No prepared pattern to export.";
            self.record("export_refused");
            return;
        }
        let bytes = self.pattern.as_str().as_bytes();
        let mut checked = [0u8; 4096];
        if save(EXPORT_TEMP, EXPORT_PATH, bytes)
            && load(EXPORT_PATH, &mut checked[..bytes.len()])
            && &checked[..bytes.len()] == bytes
        {
            self.status = "Saved and read back: rei-export.strudel (this VM session).";
            log(b"REI_EXPORT_BEGIN\n");
            log(bytes);
            log(b"\nREI_EXPORT_END\n");
            self.record("export_verified");
        } else {
            self.status = "Export failed; no successful save is claimed.";
            self.record("export_failed");
        }
    }

    fn key(&mut self, key: usize, shift: bool) -> bool {
        if self.searching {
            match key {
                1 => { self.searching = false; self.status = "Search cancelled."; }
                14 => self.query.pop(),
                28 => {
                    if let Some(found) = match_concept(self.query.as_str()) {
                        self.selected = found.index;
                        self.status = "Matched the concept to Rei's template library.";
                        self.prepare();
                        self.record("concept_match");
                    } else {
                        self.status = "No matching concept. The selected pattern is unchanged.";
                        self.record("concept_no_match");
                    }
                    self.searching = false;
                }
                _ => if let Some(c) = key_char(key, shift) { let _ = self.query.write_char(c); },
            }
            return true;
        }
        match key {
            1 => { self.record("exit"); exit(0); }
            72 => {
                self.selected = (self.selected + templates().len() - 1) % templates().len();
                self.status = "Pattern prepared from Rei's recorded defaults.";
            }
            80 => {
                self.selected = (self.selected + 1) % templates().len();
                self.status = "Pattern prepared from Rei's recorded defaults.";
            }
            75 | 12 => {
                self.bpm = self.bpm.saturating_sub(5).max(60);
                self.status = "Tempo updated. Export uses four beats per cycle.";
            }
            77 | 13 => {
                self.bpm = self.bpm.saturating_add(5).min(200);
                self.status = "Tempo updated. Export uses four beats per cycle.";
            }
            50 => {
                self.mood = (self.mood + 1) % moods().len();
                self.bpm = moods()[self.mood].default_bpm;
                self.status = "Mood selected; tempo set to its recorded range midpoint.";
            }
            19 => {
                self.bpm = DEFAULT_BPM;
                self.mood = moods().iter().position(|m| m.id == DEFAULT_MOOD_ID).unwrap_or(0);
                self.status = "Tempo and mood reset to workbench defaults.";
            }
            18 => { self.export(); return true; }
            15 => { self.sources = !self.sources; return true; }
            73 => { self.scroll = self.scroll.saturating_sub(6); return true; }
            81 => {
                let lines: usize = self.pattern.as_str().split('\n')
                    .map(|line| ((line.len() + 120) / 121).max(1)).sum();
                self.scroll = (self.scroll + 6).min(lines.saturating_sub(14));
                return true;
            }
            53 => {
                self.searching = true;
                self.query.clear();
                self.status = "Type a technical concept, then press Enter. Esc cancels.";
                return true;
            }
            _ => return false,
        }
        self.prepare();
        self.record("change");
        true
    }

    fn paint(&self, c: &mut Canvas<'_>) {
        c.rect(0, 0, c.width, c.height, BG);
        if c.width < 1920 || c.height < 1080 {
            c.text(30, 30, "Rei Pattern Workbench requires a 1920x1080 desktop.", TEXT, 1);
            c.text(30, 70, "Press Esc to return to PCP OS.", MUTED, 1);
            return;
        }
        c.rect(0, 0, c.width, 3, CYAN);
        c.text(42, 28, "REI", TEXT, 2);
        c.rect(124, 34, 2, 36, LINE);
        c.text(152, 28, "PATTERN WORKBENCH", TEXT, 2);
        c.text(154, 77, "Technical concepts, translated into musical structure.", MUTED, 1);
        c.rect(1500, 35, 372, 40, 0x16322f);
        c.text(1520, 44, "LOCAL TEMPLATE MODE", CYAN, 1);
        c.rect(40, 132, 388, 814, PANEL);
        c.border(40, 132, 388, 814, LINE);
        c.text(62, 153, "CONCEPT LIBRARY", MUTED, 1);
        c.text(62, 181, "15 original Rei templates", TEXT, 1);
        for (i, template) in templates().iter().enumerate() {
            let y = 232 + i * 43;
            if i == self.selected {
                c.rect(50, y - 7, 368, 39, 0x18343b);
                c.rect(50, y - 7, 3, 39, CYAN);
            }
            let mut n = Buffer::<8>::new();
            let _ = write!(n, "{:02}", i + 1);
            c.text(65, y, n.as_str(), if i == self.selected { CYAN } else { MUTED }, 1);
            c.text(104, y, template.name, if i == self.selected { TEXT } else { MUTED }, 1);
        }
        c.text(62, 909, "UP / DOWN  browse", MUTED, 1);
        let template = &templates()[self.selected];
        c.text(468, 135, "SELECTED PATTERN", CYAN, 1);
        c.text(468, 170, template.name, TEXT, 2);
        c.wrapped(468, 226, template.description, 120, 2, MUTED, 25);

        c.rect(468, 300, 285, 95, PANEL);
        c.text(488, 314, "TEMPO", MUTED, 1);
        let mut tempo = Buffer::<40>::new();
        let _ = write!(tempo, "{} BPM", self.bpm);
        c.text(488, 343, tempo.as_str(), CYAN, 2);
        c.rect(771, 300, 580, 95, PANEL);
        c.text(791, 314, "MOOD  [M]", MUTED, 1);
        c.text(791, 349, moods()[self.mood].label, TEXT, 1);
        c.rect(1369, 300, 503, 95, PANEL);
        c.text(1389, 314, "OUTPUT", MUTED, 1);
        c.text(1389, 349, "Strudel text / 4 beats per cycle", ROSE, 1);

        c.rect(468, 421, 1404, 432, CODE);
        c.border(468, 421, 1404, 432, LINE);
        c.rect(468, 421, 1404, 42, PANEL);
        c.text(488, 432, if self.sources { "SOURCES & SCOPE" } else { "PATTERN PREVIEW" }, MUTED, 1);
        c.text(1330, 432, "PGUP/PGDN scroll   TAB sources", MUTED, 1);
        if self.sources {
            c.text(494, 484, "REI TOEI / Shawn Jackson Dyck", TEXT, 1);
            c.text(494, 523, "Template source: data/avatar/rei_toei_strudel_patterns.json", MUTED, 1);
            c.text(494, 558, "Source revision: 84912b5ec1b9b2542ad038e3866813d26685a1d2", MUTED, 1);
            c.text(494, 593, "Mode: deterministic substitution of the recorded default parameters.", TEXT, 1);
            c.text(494, 628, "Mood selects a suggested tempo; it does not rewrite the instruments.", MUTED, 1);
            c.text(494, 663, "Playback has not been executed. No LLM or Suno service is connected.", GOLD, 1);
            c.text(494, 698, "Exports stay in this VM session unless captured by the host.", GOLD, 1);
            c.text(494, 733, "Template provenance is not a factual-evidence score.", MUTED, 1);
            c.text(494, 786, template.id, CYAN, 1);
        } else {
            c.wrapped_from(494, 480, self.pattern.as_str(), 121, 14, TEXT, 24, self.scroll);
        }

        c.rect(468, 875, 1404, 71, PANEL);
        if self.searching {
            c.border(468, 875, 1404, 71, CYAN);
            c.text(490, 886, "FIND CONCEPT", CYAN, 1);
            c.text(657, 901, self.query.as_str(), TEXT, 1);
            c.rect(657 + self.query.len * 11, 923, 11, 2, CYAN);
        } else {
            c.text(490, 886, "MUSICAL CONCEPTS", MUTED, 1);
            let mut concepts = Buffer::<256>::new();
            for (i, concept) in template.concepts.iter().enumerate() {
                if i > 0 { let _ = concepts.write_str("  /  "); }
                let _ = concepts.write_str(concept);
            }
            c.wrapped(490, 915, concepts.as_str(), 122, 1, TEXT, 22);
        }

        c.text(42, 965, self.status, CYAN, 1);
        c.text(42, 998, "Pattern prepared. Audio playback is not connected.", MUTED, 1);
        c.rect(0, 1030, c.width, 50, PANEL);
        c.text(42, 1043, "[ / ] Find   [LEFT / RIGHT] Tempo   [M] Mood   [E] Export   [R] Reset   [TAB] Sources   [ESC] Desktop", TEXT, 1);
        c.text(1590, 1043, "PCP OS  /  REI 0.1", MUTED, 1);
    }
}

fn key_char(key: usize, shift: bool) -> Option<char> {
    let ch = match key {
        2..=10 => (b'1' + (key - 2) as u8) as char,
        11 => '0', 12 => '-', 13 => '=',
        16 => 'q', 17 => 'w', 18 => 'e', 19 => 'r', 20 => 't', 21 => 'y',
        22 => 'u', 23 => 'i', 24 => 'o', 25 => 'p',
        30 => 'a', 31 => 's', 32 => 'd', 33 => 'f', 34 => 'g', 35 => 'h',
        36 => 'j', 37 => 'k', 38 => 'l',
        44 => 'z', 45 => 'x', 46 => 'c', 47 => 'v', 48 => 'b', 49 => 'n',
        50 => 'm', 51 => ',', 52 => '.', 53 => '/', 57 => ' ',
        _ => return None,
    };
    Some(if shift { ch.to_ascii_uppercase() } else { ch })
}

#[no_mangle]
pub extern "C" fn rei_main() -> ! {
    let mut display = Display::current();
    let mut app = App::new();
    app.prepare();
    display.draw(|pixels, width, height, pitch| {
        app.paint(&mut Canvas { pixels, width, height, pitch });
    });
    log(b"REI_APP_READY version=0.1 mode=offline-template-native-rust\n");
    app.record("ready");
    loop {
        let mut changed = false;
        while let Some(key) = display.next_press() {
            changed |= app.key(key, display.held[42] || display.held[54]);
        }
        if changed {
            display.draw(|pixels, width, height, pitch| {
                app.paint(&mut Canvas { pixels, width, height, pitch });
            });
        }
        sleep_us(10_000);
    }
}

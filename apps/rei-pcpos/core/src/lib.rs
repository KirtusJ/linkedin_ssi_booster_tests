//! Small allocation-free preparation core for Rei Toei on PCP OS.
//!
//! The catalog and concept-scoring rule derive from Shawn Jackson Dyck's
//! MIT-licensed Rei implementation. This port prepares upstream templates with
//! their defaults. It does not run Ollama, validate facts, play audio, or execute
//! Strudel. Tempo is a Strudel setcpm command in prepared text; mood is metadata.
#![no_std]

use core::fmt;

#[rustfmt::skip]
mod catalog;
pub use catalog::{DOMAIN_SHA256, PATTERNS_SHA256, UPSTREAM_REVISION};

pub const DEFAULT_BPM: u16 = 142;
/// App-specific initial mood; its upstream suggested midpoint is 142 BPM.
pub const DEFAULT_MOOD_ID: &str = "relentless_driving";
pub const MIN_BPM: u16 = 60;
pub const MAX_BPM: u16 = 200;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TemplateParameter {
    pub name: &'static str,
    /// Exact text substituted into the upstream template; never evaluated.
    pub value: &'static str,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PatternTemplate {
    pub id: &'static str,
    pub name: &'static str,
    pub description: &'static str,
    pub concepts: &'static [&'static str],
    pub code_template: &'static str,
    pub parameters: &'static [TemplateParameter],
    pub example: &'static str,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Mood {
    pub id: &'static str,
    pub label: &'static str,
    pub min_bpm: u16,
    pub max_bpm: u16,
    /// Integer midpoint, matching ReiToeiService::get_default_bpm.
    pub default_bpm: u16,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PatternMatch {
    pub index: usize,
    /// Twice the upstream score: exact overlap adds 2; substring overlap adds 1.
    pub score_half_units: u32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RenderError {
    InvalidIndex,
    InvalidBpm,
    InvalidMood,
    UnresolvedPlaceholder,
    OutputFull,
}

impl fmt::Display for RenderError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.write_str(match self {
            Self::InvalidIndex => "unknown template index",
            Self::InvalidBpm => "BPM must be between 60 and 200 inclusive",
            Self::InvalidMood => "unknown mood identifier",
            Self::UnresolvedPlaceholder => "unresolved or malformed template placeholder",
            Self::OutputFull => "output writer refused additional text",
        })
    }
}

pub fn templates() -> &'static [PatternTemplate] {
    catalog::TEMPLATES
}

pub fn moods() -> &'static [Mood] {
    catalog::MOODS
}

pub fn template_index(id: &str) -> Option<usize> {
    templates().iter().position(|template| template.id == id)
}

pub fn mood_by_id(id: &str) -> Option<&'static Mood> {
    moods().iter().find(|mood| mood.id == id)
}

fn equal_lower(a: &str, b: &str) -> bool {
    a.chars()
        .flat_map(char::to_lowercase)
        .eq(b.chars().flat_map(char::to_lowercase))
}

fn contains_lower(haystack: &str, needle: &str) -> bool {
    if needle.is_empty() {
        return true;
    }
    haystack.char_indices().any(|(offset, _)| {
        let mut tail = haystack[offset..].chars().flat_map(char::to_lowercase);
        needle
            .chars()
            .flat_map(char::to_lowercase)
            .all(|character| tail.next() == Some(character))
    })
}

/// Match one technical concept using upstream scoring and original-order ties.
/// Blank input is rejected instead of being allowed to match every template.
pub fn match_concept(concept: &str) -> Option<PatternMatch> {
    match_concepts(&[concept])
}

/// Multi-concept variant. Case-insensitive duplicates are counted only once,
/// matching the Python set semantics. Blank entries contribute no evidence.
pub fn match_concepts(concepts: &[&str]) -> Option<PatternMatch> {
    let mut best: Option<PatternMatch> = None;
    for (index, template) in templates().iter().enumerate() {
        let mut score = 0u32;
        for (position, concept) in concepts.iter().enumerate() {
            if concept.trim().is_empty()
                || concepts[..position]
                    .iter()
                    .any(|earlier| equal_lower(earlier, concept))
            {
                continue;
            }
            for (label_index, label) in template.concepts.iter().enumerate() {
                if template.concepts[..label_index]
                    .iter()
                    .any(|earlier| equal_lower(earlier, label))
                {
                    continue;
                }
                if equal_lower(concept, label) {
                    score = score.saturating_add(2);
                }
                if contains_lower(concept, label) || contains_lower(label, concept) {
                    score = score.saturating_add(1);
                }
            }
        }
        if score > 0 && best.map_or(true, |previous| score > previous.score_half_units) {
            best = Some(PatternMatch { index, score_half_units: score });
        }
    }
    best
}

fn validate_template(template: &PatternTemplate) -> Result<(), RenderError> {
    let mut rest = template.code_template;
    while let Some(open) = rest.find('{') {
        if rest[..open].contains('}') {
            return Err(RenderError::UnresolvedPlaceholder);
        }
        rest = &rest[open + 1..];
        let close = rest.find('}').ok_or(RenderError::UnresolvedPlaceholder)?;
        let name = &rest[..close];
        if name.contains('{') || !template.parameters.iter().any(|p| p.name == name) {
            return Err(RenderError::UnresolvedPlaceholder);
        }
        rest = &rest[close + 1..];
    }
    if rest.contains('}') {
        return Err(RenderError::UnresolvedPlaceholder);
    }
    Ok(())
}

fn write_template(template: &PatternTemplate, out: &mut impl fmt::Write) -> Result<(), RenderError> {
    let mut rest = template.code_template;
    while let Some(open) = rest.find('{') {
        out.write_str(&rest[..open]).map_err(|_| RenderError::OutputFull)?;
        rest = &rest[open + 1..];
        let close = rest.find('}').ok_or(RenderError::UnresolvedPlaceholder)?;
        let value = template.parameters.iter().find(|parameter| parameter.name == &rest[..close])
            .ok_or(RenderError::UnresolvedPlaceholder)?.value;
        out.write_str(value).map_err(|_| RenderError::OutputFull)?;
        rest = &rest[close + 1..];
    }
    out.write_str(rest).map_err(|_| RenderError::OutputFull)
}

/// Render just the exact upstream code template with its default substitutions.
/// Validation happens before output; capacity failure may leave partial output.
pub fn render_code(index: usize, out: &mut impl fmt::Write) -> Result<(), RenderError> {
    let template = templates().get(index).ok_or(RenderError::InvalidIndex)?;
    validate_template(template)?;
    write_template(template, out)
}

/// Prepare a pattern with a Strudel tempo command, mood metadata, and no execution claim.
/// A caller may choose a BPM outside the mood's suggested range, within 60..200.
/// All domain arguments and placeholders are checked before any text is emitted.
/// Four beats per cycle follows https://strudel.cc/understand/cycles/ and
/// https://live.strudel.cc/learn/faq/. Emitting this text does not execute it.
pub fn render(index: usize, bpm: u16, mood: &str, out: &mut impl fmt::Write) -> Result<(), RenderError> {
    let template = templates().get(index).ok_or(RenderError::InvalidIndex)?;
    if !(MIN_BPM..=MAX_BPM).contains(&bpm) {
        return Err(RenderError::InvalidBpm);
    }
    let mood = mood_by_id(mood).ok_or(RenderError::InvalidMood)?;
    validate_template(template)?;
    write!(out,
        "// Rei Toei / {}\n// Template: {}\n// Prepared offline from upstream defaults; not executed.\n// Tempo: {} BPM; mood: {}\n// Source: {}\n// Tempo convention: 4 beats per cycle\nsetcpm({} / 4);\n",
        template.name, template.id, bpm, mood.id, UPSTREAM_REVISION, bpm
    ).map_err(|_| RenderError::OutputFull)?;
    write_template(template, out)?;
    out.write_char('\n').map_err(|_| RenderError::OutputFull)
}

#[cfg(test)]
extern crate std;

#[cfg(test)]
mod tests {
    use super::*;
    use std::string::String;

    #[test]
    fn all_fifteen_match_python_generated_exact_substitutions() {
        assert_eq!(templates().len(), 15);
        for (index, expected) in catalog::EXPECTED_DEFAULT_CODE.iter().enumerate() {
            let mut code = String::new();
            render_code(index, &mut code).unwrap();
            assert_eq!(code, *expected, "{}", templates()[index].id);
            assert!(!code.contains('{') && !code.contains('}'));
        }
    }

    #[test]
    fn blank_and_unknown_concepts_do_not_select_templates() {
        for blank in ["", " ", "\t\n", "\u{2003}"] {
            assert_eq!(match_concept(blank), None);
        }
        assert_eq!(match_concept("violin concerto in a garden"), None);
    }

    #[test]
    fn exact_case_and_tie_behaviour_match_upstream() {
        let found = match_concept("sTaTe MaChInE").unwrap();
        assert_eq!(templates()[found.index].id, "state_machine_01");
        assert_eq!(found.score_half_units, 3);
        assert_eq!(templates()[match_concept("event loop").unwrap().index].id, "async_await_01");
        assert_eq!(match_concepts(&["recursion", "RECURSION"]), match_concept("recursion"));
        // Upstream does not trim otherwise nonblank concepts before matching.
        assert_eq!(match_concept(" recursion ").unwrap().score_half_units, 1);
    }

    #[test]
    fn original_order_is_preserved_for_two_template_ties() {
        let found = match_concepts(&["recursion", "state machine"]).unwrap();
        assert_eq!(templates()[found.index].id, "recursion_nested_01");
    }

    #[test]
    fn mood_values_are_the_upstream_midpoints() {
        assert_eq!(moods().len(), 6);
        assert_eq!(mood_by_id("dark_brooding").unwrap().default_bpm, 133);
        assert_eq!(mood_by_id("aggressive_technical").unwrap().default_bpm, 147);
        assert_eq!(mood_by_id("chaotic_glitch").unwrap().default_bpm, 164);
        for mood in moods() {
            assert_eq!(mood.default_bpm, (mood.min_bpm + mood.max_bpm) / 2);
        }
    }

    #[test]
    fn tempo_bounds_and_bad_arguments_fail_before_writing() {
        for tempo in [0, 59, 201, u16::MAX] {
            let mut output = String::new();
            assert_eq!(render(0, tempo, DEFAULT_MOOD_ID, &mut output), Err(RenderError::InvalidBpm));
            assert!(output.is_empty());
        }
        for tempo in [60, 142, 200] {
            let mut output = String::new();
            render(0, tempo, DEFAULT_MOOD_ID, &mut output).unwrap();
            assert!(output.contains("not executed"));
        }
        let mut output = String::new();
        assert_eq!(render(15, 142, DEFAULT_MOOD_ID, &mut output), Err(RenderError::InvalidIndex));
        assert_eq!(render(0, 142, "missing", &mut output), Err(RenderError::InvalidMood));
        assert!(output.is_empty());
    }

    #[test]
    fn malformed_and_missing_placeholders_are_errors() {
        for text in ["sound({missing})", "note({)", "note(})", "{{base_note}}"] {
            let mut template = templates()[0];
            template.code_template = text;
            assert_eq!(validate_template(&template), Err(RenderError::UnresolvedPlaceholder));
        }
    }

    #[test]
    fn output_capacity_failure_is_reported() {
        struct Full;
        impl fmt::Write for Full {
            fn write_str(&mut self, _: &str) -> fmt::Result { Err(fmt::Error) }
        }
        assert_eq!(render(0, 142, DEFAULT_MOOD_ID, &mut Full), Err(RenderError::OutputFull));
        assert_eq!(render_code(0, &mut Full), Err(RenderError::OutputFull));
    }
}

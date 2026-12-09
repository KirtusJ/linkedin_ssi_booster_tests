//! Clipped, allocator-free software drawing. Coordinates use a 1920x1080 canvas.
const GLYPH_W: usize = 11;
const GLYPH_H: usize = 22;
const FONT: &[u8; 95 * GLYPH_W * GLYPH_H] = include_bytes!("../assets/mono18.bin");

pub struct Canvas<'a> {
    pub pixels: &'a mut [u32],
    pub width: usize,
    pub height: usize,
    pub pitch: usize,
}

impl Canvas<'_> {
    pub fn rect(&mut self, x: usize, y: usize, w: usize, h: usize, color: u32) {
        let right = x.saturating_add(w).min(self.width);
        let bottom = y.saturating_add(h).min(self.height);
        if x >= right || y >= bottom { return; }
        for row in y..bottom {
            self.pixels[row * self.pitch + x..row * self.pitch + right].fill(color);
        }
    }

    pub fn border(&mut self, x: usize, y: usize, w: usize, h: usize, color: u32) {
        if w == 0 || h == 0 { return; }
        self.rect(x, y, w, 1, color);
        self.rect(x, y + h - 1, w, 1, color);
        self.rect(x, y, 1, h, color);
        self.rect(x + w - 1, y, 1, h, color);
    }

    pub fn text(&mut self, x: usize, y: usize, text: &str, color: u32, scale: usize) {
        let mut left = x;
        for byte in text.bytes() {
            if !(32..=126).contains(&byte) { left += GLYPH_W * scale; continue; }
            let glyph = (byte as usize - 32) * GLYPH_W * GLYPH_H;
            for gy in 0..GLYPH_H {
                for gx in 0..GLYPH_W {
                    let a = FONT[glyph + gy * GLYPH_W + gx] as u32;
                    if a == 0 { continue; }
                    for sy in 0..scale {
                        for sx in 0..scale {
                            let px = left + gx * scale + sx;
                            let py = y + gy * scale + sy;
                            if px < self.width && py < self.height {
                                let offset = py * self.pitch + px;
                                self.pixels[offset] = blend(self.pixels[offset], color, a);
                            }
                        }
                    }
                }
            }
            left += GLYPH_W * scale;
        }
    }

    pub fn wrapped(&mut self, x: usize, y: usize, text: &str, columns: usize,
                   max_lines: usize, color: u32, line_height: usize) -> usize {
        self.wrapped_from(x, y, text, columns, max_lines, color, line_height, 0)
    }

    pub fn wrapped_from(&mut self, x: usize, y: usize, text: &str, columns: usize,
                        max_lines: usize, color: u32, line_height: usize, skip: usize) -> usize {
        let mut row = 0;
        let mut logical_row = 0;
        for logical in text.split('\n') {
            if row >= max_lines { break; }
            if logical.is_empty() {
                if logical_row >= skip { row += 1; }
                logical_row += 1;
                continue;
            }
            let mut rest = logical;
            while !rest.is_empty() && row < max_lines {
                let mut end = rest.len().min(columns);
                while !rest.is_char_boundary(end) { end -= 1; }
                if end == 0 { break; }
                if logical_row >= skip {
                    self.text(x, y + row * line_height, &rest[..end], color, 1);
                    row += 1;
                }
                rest = &rest[end..];
                logical_row += 1;
            }
        }
        row
    }
}

fn blend(background: u32, foreground: u32, alpha: u32) -> u32 {
    let channel = |shift: u32| {
        ((((foreground >> shift) & 255u32) * alpha
            + ((background >> shift) & 255u32) * (255u32 - alpha)) / 255u32) << shift
    };
    channel(16) | channel(8) | channel(0)
}

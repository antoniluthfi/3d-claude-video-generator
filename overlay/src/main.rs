//! Captions and big numbers over the rendered 3D picture. scripts/overlay.py writes the folder in
//! OVERLAY_DIR: spec.json, and media/ with shot.mp4 and the caption font. Nothing here is per video.
use std::process::ExitCode;

use fframes::captions::{CaptionMode, CaptionRect, CaptionTrack, Captions};
use fframes::{
    AudioMap, Duration, EncoderOptions, FFramesContext, FFramesSyncedVideoFrame, FontQuery, Frame,
    MediaDirectory, RenderOptions, Svgr, SyncVideoFrameInput, Video, cli, pix_fmt::YuvMatrix, svgr,
};
use serde::Deserialize;

const W: f32 = 720.0;
const SAFE_WIDTH: f32 = 562.0; // apps cover 11% on each side

#[derive(Deserialize)]
struct Spec {
    frames: usize,
    draft: bool,
    guides: bool,
    family: String,
    weight: u16,
    caption_size: usize,
    caption_color: String,
    highlight: String,
    tracks: Vec<Track>,
    overlays: Vec<Overlay>,
    #[serde(default)]
    graphics: Vec<Graphic>,
}

/// Captions that sit at the same height.
#[derive(Deserialize)]
struct Track {
    bottom: f64,
    cues: serde_json::Value,
}

#[derive(Deserialize)]
struct Overlay {
    text: String,
    start: f32,
    end: f32,
    size: f32,
    color: String,
    center: f32,
    top: f32,
    bottom: f32,
    number: Option<Number>,
    /// The number line as it reads at the end; its width decides the size.
    #[serde(skip)]
    last: String,
}

/// An animated infographic. kind: "tag" (a pill with one line), "bars" (items compared), "people"
/// (marked of total figures), "measure" (a dimension line growing across the thing being measured while its
/// value counts up: width, value, unit, grow seconds), "stamp" (one loud word or sign, placed with x, size, tilt), "share" (one percentage on a full bar: items[0]), "trend" (a line with an arrow, direction 1 up or -1 down), "gauge" (an instrument
/// running from `from` to value in `grow` seconds beside a scrolling ruler: title, unit).
#[derive(Deserialize)]
struct Graphic {
    kind: String,
    start: f32,
    end: f32,
    top: f32,
    color: String,
    title: String,
    #[serde(default)]
    note: String,
    #[serde(default)]
    items: Vec<Item>,
    #[serde(default)]
    total: usize,
    #[serde(default)]
    marked: usize,
    #[serde(default)]
    direction: i32,
    /// "stamp" only: centre in px, letter size, tilt in degrees.
    #[serde(default)]
    x: Option<f32>,
    #[serde(default)]
    size: Option<f32>,
    #[serde(default)]
    tilt: f32,
    /// "measure" only: length of the line in px, the number reached, what is written after it, seconds to get there.
    #[serde(default)]
    width: Option<f32>,
    #[serde(default)]
    value: f32,
    #[serde(default)]
    unit: String,
    #[serde(default)]
    grow: Option<f32>,
    /// "gauge" only: the reading at the start.
    #[serde(default)]
    from: f32,
    /// "measure" only: draw the line downwards from the top, with the number to its right.
    #[serde(default)]
    vertical: bool,
}

#[derive(Deserialize)]
struct Item {
    label: String,
    value: f32,
    text: String,
}

/// Whole number with dots between the thousands.
fn dotted(value: f32) -> String {
    let whole = format!("{}", value.round() as i64);
    let mut out = String::new();
    for (i, c) in whole.chars().enumerate() {
        if i > 0 && (whole.len() - i) % 3 == 0 {
            out.push('.');
        }
        out.push(c);
    }
    out
}

fn ease(t: f32) -> f32 {
    1.0 - (1.0 - t.clamp(0.0, 1.0)).powi(3)
}

/// A number that counts up to its value.
#[derive(Deserialize)]
struct Number {
    prefix: String,
    value: f64,
    decimals: usize,
    thousands: String,
    decimal: String,
    suffix: String,
    /// Written under the number when present, otherwise everything is one line.
    label: Option<String>,
}

impl Number {
    fn at(&self, progress: f64) -> String {
        let fixed = format!("{:.*}", self.decimals, self.value * progress);
        let (whole, rest) = fixed.split_once('.').unwrap_or((&fixed, ""));
        let mut out = String::new();
        for (i, c) in whole.chars().enumerate() {
            if i > 0 && (whole.len() - i) % 3 == 0 {
                out.push_str(&self.thousands);
            }
            out.push(c);
        }
        if !rest.is_empty() {
            out = format!("{out}{}{rest}", self.decimal);
        }
        format!("{}{out}{}", self.prefix, self.suffix)
    }
}

struct Picture {
    spec: Spec,
    captions: Vec<Captions>,
}

/// 0 to 1 with one soft overshoot (spring, stiffness 260, damping 16).
fn spring(t: f32) -> f32 {
    1.0 - (-8.0 * t).exp() * ((14.0 * t).cos() + 8.0 / 14.0 * (14.0 * t).sin())
}

impl Picture {
    fn overlay<'a>(&'a self, o: &'a Overlay, t: f32, frame: &mut Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let since = t - o.start;
        let mut width = |text: &'a str, size: f32| {
            let font = FontQuery {
                family: &self.spec.family,
                size: size as usize,
                weight: self.spec.weight,
                ..Default::default()
            };
            frame.text_width(ctx, font, text).unwrap_or(0) as f32
        };
        let progress = 1.0 - (1.0 - (since / 0.75).clamp(0.0, 1.0)).powi(3);
        let line = o.number.as_ref().map_or_else(|| o.text.clone(), |n| n.at(progress as f64));
        let label = o.number.as_ref().and_then(|n| n.label.as_deref());

        // sizes and heights relative to the middle of the block
        let s = o.size;
        let (big, small) = if label.is_some() { (s * 1.93, s * 0.82) } else { (s, 0.0) };
        let (above, below) = if label.is_some() { (s * 1.5, s * 1.5) } else { (s * 0.55, s * 0.5) };
        let widest = width(&o.last, big).max(label.map_or(0.0, |l| width(l, small)));
        let fit = (SAFE_WIDTH / widest.max(1.0)).min((o.bottom - o.top) / (above + below)).min(1.0);
        let y = o.center.min(o.bottom - below * fit).max(o.top + above * fit);
        let scale = fit * (0.4 + 0.6 * spring(since));
        let place = format!("translate({} {y}) scale({scale})", W / 2.0);
        let opacity = ((o.end - t) / 0.12).clamp(0.0, 1.0);

        let body = if let Some(label) = label {
            let (half, bar) = (s * 2.5, (s * 5.0 * progress).max(0.5));
            svgr!(<g>
                <text x="0" y={s * 0.1} font-size={big} stroke-width={s * 0.18}>{line}</text>
                <text x="0" y={s * 1.06} font-size={small} stroke-width={s * 0.14}>{label.to_string()}</text>
                <rect x={-half} y={s * 1.34} width={half * 2.0} height={s * 0.14} rx={s * 0.07}
                    fill="#000000" fill-opacity="0.55" stroke="none" />
                <rect x={-half} y={s * 1.34} width={bar} height={s * 0.14} rx={s * 0.07} stroke="none" />
            </g>)
        } else {
            svgr!(<text x="0" y={s * 0.38} font-size={big} stroke-width={(s * 0.1).max(10.0)}>{line}</text>)
        };
        svgr!(
            <g transform={place} opacity={opacity} font-family={self.spec.family.as_str()}
                font-weight={self.spec.weight as i32} text-anchor="middle" fill={o.color.as_str()}
                stroke="#000000" stroke-opacity="0.85" stroke-linejoin="round" paint-order="stroke">
                {body}
            </g>
        )
    }

    fn graphic<'a>(&'a self, g: &'a Graphic, t: f32, frame: &mut Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let since = t - g.start;
        let opacity = ((g.end - t) / 0.18).clamp(0.0, 1.0) * (since / 0.12).clamp(0.0, 1.0);
        let mut width = |text: &'a str, size: f32| {
            let font = FontQuery {
                family: &self.spec.family,
                size: size as usize,
                weight: self.spec.weight,
                ..Default::default()
            };
            frame.text_width(ctx, font, text).unwrap_or(0) as f32
        };
        // text drawn no wider than `room`
        let mut fit = |text: &'a str, size: f32, room: f32| size * (room / width(text, size).max(1.0)).min(1.0);
        let color = g.color.as_str();
        let body = match g.kind.as_str() {
            "tag" => {
                let size = fit(&g.title, 40.0, SAFE_WIDTH - 90.0);
                let w = width(&g.title, size) + 76.0;
                let slide = (spring(since) - 1.0) * 36.0;
                let shift = format!("translate({slide} 0)");
                svgr!(<g transform={shift}>
                    <rect x={-w / 2.0} y="0" width={w} height="72" rx="36" fill="#0b1018" fill-opacity="0.82" />
                    <circle cx={-w / 2.0 + 30.0} cy="36" r={8.0 + 2.5 * (since * 6.0).sin()} fill={color} />
                    <text x="16" y={36.0 + size * 0.36} font-size={size} fill="#ffffff">{g.title.as_str()}</text>
                </g>)
            }
            "bars" => {
                let top_value = g.items.iter().map(|i| i.value).fold(0.0_f32, f32::max).max(0.0001);
                let height = 84.0 + 92.0 * g.items.len() as f32;
                let title_size = fit(&g.title, 36.0, 500.0);
                let rows: Vec<Svgr> = g
                    .items
                    .iter()
                    .enumerate()
                    .map(|(k, item)| {
                        let u = ease((since - 0.15 - 0.55 * k as f32) / 0.6);
                        let y = 82.0 + 92.0 * k as f32;
                        let bar = (500.0 * item.value / top_value * u).max(14.0);
                        let fill = if k + 1 == g.items.len() { color } else { "#c9d2de" };
                        svgr!(<g opacity={(u * 3.0).min(1.0)}>
                            <text x="-250" y={y + 30.0} font-size="28" fill="#ffffff" text-anchor="start">{item.label.as_str()}</text>
                            <text x="250" y={y + 30.0} font-size="32" fill={fill} text-anchor="end">{item.text.as_str()}</text>
                            <rect x="-250" y={y + 44.0} width="500" height="24" rx="12" fill="#ffffff" fill-opacity="0.14" />
                            <rect x="-250" y={y + 44.0} width={bar} height="24" rx="12" fill={fill} />
                        </g>)
                    })
                    .collect();
                svgr!(<g>
                    <rect x="-275" y="0" width="550" height={height} rx="30" fill="#0b1018" fill-opacity="0.8" />
                    <text x="0" y="54" font-size={title_size} fill="#ffffff">{g.title.as_str()}</text>
                    {rows}
                </g>)
            }
            "people" => {
                let n = g.total.max(1);
                let step = 500.0 / n as f32;
                let title_size = fit(&g.title, 34.0, 500.0);
                let note_size = fit(&g.note, 34.0, 500.0);
                let lit = ease((since - 0.2 - 0.07 * n as f32) / 0.35);
                let figures: Vec<Svgr> = (0..n)
                    .map(|k| {
                        let u = spring((since - 0.1 - 0.07 * k as f32).max(0.0));
                        let x = -250.0 + step * (k as f32 + 0.5);
                        let on = k < g.marked && lit > 0.0;
                        let fill = if on { color } else { "#c9d2de" };
                        let jump = if on { -10.0 * (std::f32::consts::PI * lit).sin() } else { 0.0 };
                        let place = format!("translate({x} {}) scale({})", 138.0 + jump, u * (step / 50.0).min(1.1));
                        svgr!(<g transform={place} fill={fill}>
                            <circle cx="0" cy="-48" r="13" />
                            <path d="M -18 -4 C -18 -40 18 -40 18 -4 L 12 -4 L 10 40 L 2 40 L 0 8 L -2 40 L -10 40 L -12 -4 Z" />
                        </g>)
                    })
                    .collect();
                svgr!(<g>
                    <rect x="-275" y="0" width="550" height="250" rx="30" fill="#0b1018" fill-opacity="0.8" />
                    <text x="0" y="48" font-size={title_size} fill="#ffffff">{g.title.as_str()}</text>
                    {figures}
                    <text x="0" y="226" font-size={note_size} fill={color} opacity={lit}>{g.note.as_str()}</text>
                </g>)
            }
            "measure" if g.vertical => {
                let u = ((since - 0.15) / g.grow.unwrap_or(1.0)).clamp(0.0, 1.0);
                let u = u * u * (3.0 - 2.0 * u);
                let long = g.width.unwrap_or(260.0);
                let tip = long * u;
                let number = dotted(g.value * u);
                let line = format!("M 0 0 L 0 {tip}");
                let start = "M -24 0 L 24 0";
                let end = format!("M -24 {tip} L 24 {tip}");
                svgr!(<g stroke-linecap="round" stroke-linejoin="round" paint-order="stroke">
                    <path d={line.clone()} stroke="#000000" stroke-opacity="0.75" stroke-width="16" fill="none" />
                    <path d={line} stroke={color} stroke-width="8" fill="none" />
                    <path d={start} stroke="#ffffff" stroke-width="8" fill="none" />
                    <path d={end} stroke="#ffffff" stroke-width="8" fill="none" />
                    <text x="46" y={long * 0.5 + 34.0} font-size="110" fill={color} stroke="#000000" stroke-width="18" text-anchor="start">{number}</text>
                    <text x="112" y={long * 0.5 + 34.0} font-size="48" fill="#ffffff" stroke="#000000" stroke-width="10" text-anchor="start">{g.unit.as_str()}</text>
                </g>)
            }
            "gauge" => {
                let u = ((since - 0.05) / g.grow.unwrap_or(1.5)).clamp(0.0, 1.0);
                let u = u * u * (3.0 - 2.0 * u);
                let reading = g.from + (g.value - g.from) * u;
                let number = dotted(reading);
                // the ruler passes behind a fixed pointer; one big step every 72 px
                let step = ((g.value - g.from).abs() / 12.0).max(1.0);
                let shift = reading / step * 24.0;
                let marks: Vec<Svgr> = (-3..=3)
                    .map(|k| {
                        let n = (shift / 24.0).floor() as i64 + k;
                        let y = 66.0 + n as f32 * 24.0 - shift;
                        let fade = (1.0 - ((y - 66.0) / 58.0).abs()).clamp(0.0, 1.0);
                        let long = if n % 3 == 0 { 34.0 } else { 18.0 };
                        svgr!(<rect x="-172" y={y - 2.0} width={long} height="4" rx="2" fill="#ffffff" fill-opacity={fade * 0.85} />)
                    })
                    .collect();
                let title_size = fit(&g.title, 26.0, 250.0);
                let size = fit("00.000 M", 62.0, 250.0);
                let text = format!("{number} {}", g.unit);
                svgr!(<g>
                    <rect x="-195" y="0" width="390" height="132" rx="28" fill="#0b1018" fill-opacity="0.8" />
                    {marks}
                    <path d="M -116 66 L -134 56 L -134 76 Z" fill={color} />
                    <text x="-98" y="40" font-size={title_size} fill="#9fb4c4" text-anchor="start">{g.title.as_str()}</text>
                    <text x="-98" y="104" font-size={size} fill={color} text-anchor="start">{text}</text>
                </g>)
            }
            "measure" => {
                // linear at first and settling at the end, so the line visibly travels across
                let u = ((since - 0.15) / g.grow.unwrap_or(1.5)).clamp(0.0, 1.0);
                let u = u * u * (3.0 - 2.0 * u);
                let half = g.width.unwrap_or(560.0) / 2.0;
                let tip = -half + 2.0 * half * u;
                let whole = format!("{}", (g.value * u).round() as i64);
                let mut number = String::new();
                for (i, c) in whole.chars().enumerate() {
                    if i > 0 && (whole.len() - i) % 3 == 0 {
                        number.push('.');
                    }
                    number.push(c);
                }
                let unit_size = fit(&g.unit, 44.0, SAFE_WIDTH - 40.0);
                let line = format!("M {} 200 L {tip} 200", -half);
                let start = format!("M {} 176 L {} 224", -half, -half);
                let end = format!("M {tip} 176 L {tip} 224");
                svgr!(<g stroke-linecap="round" stroke-linejoin="round" paint-order="stroke">
                    <path d={line.clone()} stroke="#000000" stroke-opacity="0.75" stroke-width="16" fill="none" />
                    <path d={line} stroke={color} stroke-width="8" fill="none" />
                    <path d={start} stroke="#ffffff" stroke-width="8" fill="none" />
                    <path d={end} stroke="#ffffff" stroke-width="8" fill="none" />
                    <text x="0" y="112" font-size="124" fill={color} stroke="#000000" stroke-width="18">{number}</text>
                    <text x="0" y="166" font-size={unit_size} fill="#ffffff" stroke="#000000" stroke-width="10">{g.unit.as_str()}</text>
                </g>)
            }
            "stamp" => {
                let size = fit(&g.title, g.size.unwrap_or(72.0), SAFE_WIDTH - 80.0);
                let w = (width(&g.title, size) + size).max(size * 1.5);
                let h = size * 1.5;
                let pop = 0.5 + 0.5 * spring(since);
                let place = format!("translate(0 {}) rotate({}) scale({pop})", h / 2.0, g.tilt);
                svgr!(<g transform={place}>
                    <rect x={-w / 2.0} y={-h / 2.0} width={w} height={h} rx={size * 0.2} fill={color}
                        stroke="#ffffff" stroke-width={size * 0.08} />
                    <text x="0" y={size * 0.36} font-size={size} fill="#ffffff">{g.title.as_str()}</text>
                </g>)
            }
            "share" => {
                let item = g.items.first();
                let value = item.map_or(0.0, |i| i.value.clamp(0.0, 100.0));
                let text = item.map_or("", |i| i.text.as_str());
                let title_size = fit(&g.title, 34.0, 500.0);
                let text_size = fit(text, 28.0, 500.0);
                let u = ease((since - 0.2) / 0.7);
                let bar = (500.0 * value / 100.0 * u).max(10.0);
                svgr!(<g>
                    <rect x="-275" y="0" width="550" height="152" rx="28" fill="#0b1018" fill-opacity="0.82" />
                    <text x="0" y="46" font-size={title_size} fill="#ffffff">{g.title.as_str()}</text>
                    <rect x="-250" y="66" width="500" height="28" rx="14" fill="#ffffff" fill-opacity="0.2" />
                    <rect x="-250" y="66" width={bar} height="28" rx={(bar / 2.0).min(14.0)} fill={color} />
                    <text x="0" y="132" font-size={text_size} fill={color}>{text}</text>
                </g>)
            }
            "trend" => {
                let up = if g.direction < 0 { -1.0 } else { 1.0 };
                let title_size = fit(&g.title, 36.0, 480.0);
                let u = ease((since - 0.15) / 1.1);
                let shape = [0.0_f32, 0.12, 0.06, 0.34, 0.27, 0.62, 0.55, 1.0];
                let point = |k: usize| {
                    let x = -200.0 + 400.0 * k as f32 / (shape.len() - 1) as f32;
                    (x, 150.0 - up * 62.0 * (2.0 * shape[k] - 1.0))
                };
                let reach = u * (shape.len() - 1) as f32;
                let full = reach.floor() as usize;
                let mut tip = point(0);
                let mut before = tip;
                let mut d = format!("M {} {}", tip.0, tip.1);
                for k in 1..=full.min(shape.len() - 1) {
                    before = tip;
                    tip = point(k);
                    d.push_str(&format!(" L {} {}", tip.0, tip.1));
                }
                if full < shape.len() - 1 && reach > full as f32 {
                    let (a, b, f) = (point(full), point(full + 1), reach - full as f32);
                    before = a;
                    tip = (a.0 + (b.0 - a.0) * f, a.1 + (b.1 - a.1) * f);
                    d.push_str(&format!(" L {} {}", tip.0, tip.1));
                }
                let angle = (tip.1 - before.1).atan2(tip.0 - before.0).to_degrees();
                let head = format!("translate({} {}) rotate({angle})", tip.0, tip.1);
                svgr!(<g>
                    <rect x="-250" y="0" width="500" height="260" rx="30" fill="#0b1018" fill-opacity="0.8" />
                    <text x="0" y="52" font-size={title_size} fill="#ffffff">{g.title.as_str()}</text>
                    <path d={d} fill="none" stroke={color} stroke-width="12" stroke-linejoin="round" stroke-linecap="round" />
                    <g transform={head}><path d="M 26 0 L -10 -20 L -10 20 Z" fill={color} /></g>
                    <text x="0" y="244" font-size="20" fill="#9aa6b8">{g.note.as_str()}</text>
                </g>)
            }
            _ => Svgr::empty(),
        };
        // the panel grows in from slightly small
        let grow = if g.kind == "tag" || g.kind == "stamp" || g.kind == "measure" || g.kind == "gauge" { 1.0 } else { 0.7 + 0.3 * spring(since) };
        let place = format!("translate({} {}) scale({grow})", g.x.unwrap_or(W / 2.0), g.top);
        svgr!(
            <g transform={place} opacity={opacity} font-family={self.spec.family.as_str()}
                font-weight={self.spec.weight as i32} text-anchor="middle">
                {body}
            </g>
        )
    }
}

impl Video for Picture {
    const FPS: usize = 30;
    const WIDTH: usize = 720;
    const HEIGHT: usize = 1280;

    fn duration(&self) -> Duration<'_> {
        Duration::Frames(self.spec.frames)
    }

    fn audio(&self) -> AudioMap<'_> {
        AudioMap::none()
    }

    fn render_frame<'a>(&'a self, mut frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let t = frame.index as f32 / Self::FPS as f32;
        let shot = frame
            .get_synced_video_frame(ctx, "shot.mp4", &SyncVideoFrameInput::default())
            .map_or_else(Svgr::empty, |v| {
                let image = v.into_image();
                svgr!(<image href={image.href()} width="720" height="1280" />)
            });
        let captions: Vec<Svgr> = self
            .captions
            .iter()
            .map(|c| {
                // the spoken word pops for a moment while it changes colour
                c.highlight_with(&mut frame, ctx, |scope, text| {
                    let e = scope.elapsed().unwrap_or(1.0) as f32;
                    let s = 1.0 + 0.10 * (1.0 - (e / 0.18).clamp(0.0, 1.0)).powi(2);
                    let (x, y) = (scope.width() as f32 / 2.0, scope.height() as f32 / 2.0);
                    let m = format!("translate({} {}) scale({s})", x * (1.0 - s), y * (1.0 - s));
                    svgr!(<g transform={m}>{text}</g>)
                })
            })
            .collect();
        let overlays: Vec<Svgr> = self
            .spec
            .overlays
            .iter()
            .filter(|o| o.start <= t && t < o.end)
            .map(|o| self.overlay(o, t, &mut frame, ctx))
            .collect();
        let graphics: Vec<Svgr> = self
            .spec
            .graphics
            .iter()
            .filter(|g| g.start <= t && t < g.end)
            .map(|g| self.graphic(g, t, &mut frame, ctx))
            .collect();
        let guides = if self.spec.guides {
            svgr!(<g fill="#ff0000" fill-opacity="0.3">
                <rect x="0" y="0" width="720" height="179" />
                <rect x="0" y="832" width="720" height="448" />
                <rect x="0" y="179" width="79" height="653" />
                <rect x="641" y="179" width="79" height="653" />
            </g>)
        } else {
            Svgr::empty()
        };
        svgr!(
            <svg xmlns="http://www.w3.org/2000/svg" width="720" height="1280" viewBox="0 0 720 1280">
                {shot}{graphics}{overlays}{captions}{guides}
            </svg>
        )
    }
}

fn load(dir: &std::path::Path) -> Result<Picture, Box<dyn std::error::Error>> {
    let mut spec: Spec = serde_json::from_slice(&std::fs::read(dir.join("spec.json"))?)?;
    for o in &mut spec.overlays {
        o.last = o.number.as_ref().map_or_else(|| o.text.clone(), |n| n.at(1.0));
    }
    let mut captions = vec![];
    for track in &spec.tracks {
        let parsed = CaptionTrack::parse(&serde_json::json!({ "cues": track.cues }).to_string())?;
        // room for a second line above the first, for words too long to share one
        let height = spec.caption_size as f64 * 2.6;
        captions.push(
            Captions::new(parsed, CaptionRect::new(20.0, track.bottom - height, 680.0, height))
                .font(spec.family.as_str(), spec.caption_size)
                .font_weight(spec.weight)
                .mode(CaptionMode::Highlight)
                .upcoming_fill(spec.caption_color.as_str())
                .spoken_fill(spec.caption_color.as_str())
                .active_fill(spec.highlight.as_str())
                .outline("#000000", spec.caption_size as f64 * 0.16),
        );
    }
    Ok(Picture { spec, captions })
}

fn main() -> ExitCode {
    let dir = std::path::PathBuf::from(std::env::var_os("OVERLAY_DIR").expect("OVERLAY_DIR is not set"));
    let picture = match load(&dir) {
        Ok(picture) => picture,
        Err(error) => {
            eprintln!("spec.json: {error}");
            return ExitCode::FAILURE;
        }
    };
    let directory = MediaDirectory::read_folder(dir.join("media")).expect("media folder");
    let media = directory.process_media_source().expect("media");
    let quality: &[(&str, &str)] =
        if picture.spec.draft { &[("crf", "23"), ("preset", "veryfast")] } else { &[("crf", "18"), ("preset", "medium")] };
    cli::new(
        &picture,
        RenderOptions {
            media: Some(&media),
            video_encoder_options: EncoderOptions {
                preferred_encoder: Some("libx264"),
                color_matrix: YuvMatrix::Bt709,
                codec_params: Some(quality),
                gop_size: 60,
                ..Default::default()
            },
            ..Default::default()
        },
    )
    .run()
}

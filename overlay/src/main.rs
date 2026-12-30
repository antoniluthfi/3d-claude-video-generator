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
                {shot}{overlays}{captions}{guides}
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

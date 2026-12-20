# Polyester

[Reel with @archallenge_](Polyester-archallenge.mp4) · [Cover](Cover-archallenge.png) · [Stereo master](Polyester.wav) · [Clean version](Polyester.mp4)

The default render includes a small Instagram icon and @archallenge_ in the top left of the plot. Use `reel.py --clean` to render the unmarked version.

The 23.4-second cut opens with a rising pitch and five sine sweeps. The melody starts at 3.30 seconds. Three kicks lead into the bass at 8.03 seconds. The last fill continues the corresponding passage from 7.68 seconds earlier because the linked clip ends mid-phrase.

## Sources

- [Soundfunc on Instagram](https://www.instagram.com/reel/DhH_7E8Tgl6/) supplied the format and timing reference. The original is saved as `reference/soundfunc.mp4`. No audio or frames from this file appear in the export.
- [Polyester Spiderman Edit on YouTube](https://www.youtube.com/watch?v=zswT92VzOYM), uploaded by BlackRob183 and credited to foryouamv, is saved as `reference/polyester.mp4`. It supplies the live-action background and the music for spectral analysis. Its embedded 4UAMV credit remains visible.

## Sound

The opening and the kicks are synthesized directly. For the main music, `synth.py` estimates stereo Fourier coefficients from the YouTube track. Every 2.5 ms it uses a 40 ms window to select 256 frequency bins per channel and a 10 ms window for 48 transient components. It reconstructs the selected terms with overlapping windows, replaces the low end under the roll with a 36.71 Hz oscillator and phase-locked harmonics, then adds percussion, short stereo reflections and soft limiting. The result is a source-derived resynthesis.

The MP4 has an extra 1.5 dB of headroom for AAC encoding.

The graphics show the opening functions, an approximate pitch model for the trill, then three tracked frequency bands. The smaller equations show selected stages of the signal chain. The three changing cosine terms are the strongest left-channel components of a sampled analysis window, refreshed every 80 ms so the numbers can be read. Trace smoothing suppresses rapid jumps between harmonics.

## Rebuild on this Mac

From the project directory with FFmpeg available, run the following commands.

```sh
.venv/bin/python synth.py
.venv/bin/python reel.py
ffmpeg -loglevel error -y -ss 15.58 -i Polyester-archallenge.mp4 -frames:v 1 Cover-archallenge.png
```

To recreate the Python environment, use `uv venv --python 3.12 .venv` and `uv pip install -r requirements.txt`. The renderer uses the macOS Helvetica Neue and STIX fonts. To regenerate the frame cache after changing the background, delete `work/frames.rgb`. The cache is built for the supplied 579-frame clip.

## Suggested caption

I turned the Polyester edit into a math problem. Wait for the bass at 0:08. 🔊

Inspired by @soundfunc · original edit by @foryouamv

## Website

[Watch and download the full-resolution reel](https://thepeeps191.github.io/soundreel1/).

The repository is public, including the clean exports and source material. GitHub Pages serves only the dedicated `gh-pages` branch. The player uses native video controls, inline playback and a direct, same-origin download. No JavaScript or build tools are needed on the website.

After pushing changes to `main`, run `./publish.sh` from an authenticated checkout. It builds the Pages branch from a fixed list of files on `origin/main` using a temporary Git index. The HTML, fonts, font licenses and `.nojekyll` come from `site/`. The poster and watermarked MP4 come from the project root. GitHub Pages deploys the branch automatically.

The display and text fonts are Instrument Serif and Instrument Sans, distributed by Fontsource under the SIL Open Font License. The license files are in [site/fonts](site/fonts/).

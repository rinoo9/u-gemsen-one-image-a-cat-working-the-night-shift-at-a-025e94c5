# Third Shift Again

[![make.fun](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5?utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![rank](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/rinoo9/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/rank.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5?utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![reward](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/rinoo9/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/reward.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5?utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)

One image for the make.fun bounty "One Image: A Cat Working the Night
Shift at a Convenience Store": an orange tabby in a tiny staff vest and
cap works the 3 a.m. till, one paw flat on the glowing scanner, the
other hovering over the register keys, while the only customer yawns
into his coffee. The wall clock, the neon window sign, the stocked
shelves, and the humming drinks fridge set the hour without a caption.

## How it works

`main.py` is pure Python standard library. It carries its own small
rasterizer (gradients, ellipses, scanline polygons, thick strokes,
alpha glows, a vignette, and fine deterministic grain) plus a
hand-rolled PNG encoder built on `zlib` and CRC chunks, so it runs
anywhere Python 3 does, with nothing to install.

## Run it

```sh
python3 main.py
```

The picture is written to `entry.png` inside the directory named by
`MAKEFUN_OUTPUT_DIR`, or `/output` when that variable is unset. The
image is 1024x1024 and the render is deterministic: every run produces
byte-identical output.

## License

MIT, see `LICENSE`.

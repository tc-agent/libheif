#!/usr/bin/env python3
#
# HEIF codec.
# Copyright (c) 2026 struktur AG, Joachim Bauch <bauch@struktur.de>
#
# This file is part of libheif.
#
# libheif is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as
# published by the Free Software Foundation, either version 3 of
# the License, or (at your option) any later version.
#
# libheif is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with libheif.  If not, see <http://www.gnu.org/licenses/>.

"""Generate seed corpora for the encoder_fuzzer and color_conversion_fuzzer
harnesses.

Unlike the file/box/tile/api harnesses (which parse whole HEIF containers and
can therefore be seeded with the sample images bundled in the repository),
these two harnesses consume a small structured byte layout. A useful seed must
be constructed to match that layout, which is what this script does. Run as:

    generate_fuzzer_seeds.py <output-directory>

It writes <output-directory>/encoder_fuzzer/* and
<output-directory>/color_conversion_fuzzer/*.
"""

import os
import struct
import sys


def write(path, data):
    with open(path, "wb") as f:
        f.write(data)


def gen_encoder(out_dir):
    """encoder_fuzzer layout (see encoder_fuzzer.cc):

      byte 0 : bits 0-6 lossy quality (0-100), bit 7 lossless flag
      byte 1 : high nibble heif_compression_format (1-10), low nibble encoder
      byte 2 : width  = byte + 16
      byte 3 : height = byte + 16
      rest   : tiled across the image planes as pixel content
    """
    os.makedirs(out_dir, exist_ok=True)
    count = 0
    for fmt in range(1, 11):          # heif_compression_format HEVC..HTJ2K
        for encoder in range(0, 3):   # encoder index within the format
            for lossless in (0, 1):
                for quality in (0, 50, 100):
                    for (wb, hb) in ((0, 0), (16, 16), (64, 48)):
                        header = bytes([
                            (quality & 0x7F) | (0x80 if lossless else 0),
                            ((fmt & 0x0F) << 4) | (encoder & 0x0F),
                            wb, hb,
                        ])
                        # Some pixel content for the mutator to work from.
                        content = bytes((i * 53 + 7) & 0xFF for i in range(64))
                        name = f"f{fmt}_e{encoder}_l{lossless}_q{quality}_{wb}x{hb}"
                        write(os.path.join(out_dir, name), header + content)
                        count += 1
    return count


# heif_colorspace / heif_chroma values accepted by color_conversion_fuzzer.
CS_YCBCR, CS_RGB, CS_MONO = 0, 1, 2
CH_MONO, CH_420, CH_422, CH_444, CH_iRGB, CH_iRGBA = 0, 1, 2, 3, 10, 11


def _plane_size(colorspace, chroma, width, height):
    if colorspace == CS_YCBCR:
        if chroma == CH_420:
            return width * height + 2 * ((width // 2) * (height // 2))
        if chroma == CH_422:
            return width * height + 2 * ((width // 2) * height)
        if chroma == CH_444:
            return 3 * width * height
    elif colorspace == CS_RGB:
        if chroma == CH_iRGB:
            return width * height * 3
        if chroma == CH_iRGBA:
            return width * height * 4
    elif colorspace == CS_MONO:
        return width * height
    return None


def gen_color_conversion(out_dir):
    """color_conversion_fuzzer layout (see color_conversion_fuzzer.cc):

      u16 width, u16 height, u8 bit_depth, u8 alpha,
      u8 in_chroma, u8 in_colorspace, u8 out_chroma, u8 out_colorspace,
      followed by raw plane data sized for the input colorspace/chroma.
    """
    os.makedirs(out_dir, exist_ok=True)
    width = height = 8
    combos = [
        (CS_YCBCR, CH_420), (CS_YCBCR, CH_422), (CS_YCBCR, CH_444),
        (CS_RGB, CH_iRGB), (CS_RGB, CH_iRGBA), (CS_MONO, CH_MONO),
    ]
    count = 0
    for (in_cs, in_ch) in combos:
        plane = _plane_size(in_cs, in_ch, width, height)
        for (out_cs, out_ch) in combos:
            for alpha in (0, 1):
                header = struct.pack(">HHBBBBBB", width, height, 8, alpha,
                                     in_ch, in_cs, out_ch, out_cs)
                body = bytes((i * 37 + 11) & 0xFF for i in range(plane))
                if alpha:
                    body += bytes((i * 13) & 0xFF for i in range(width * height))
                name = f"i{in_cs}_{in_ch}_o{out_cs}_{out_ch}_a{alpha}"
                write(os.path.join(out_dir, name), header + body)
                count += 1
    return count


def main():
    if len(sys.argv) != 2:
        sys.exit(f"usage: {sys.argv[0]} <output-directory>")
    root = sys.argv[1]
    ne = gen_encoder(os.path.join(root, "encoder_fuzzer"))
    nc = gen_color_conversion(os.path.join(root, "color_conversion_fuzzer"))
    print(f"generated {ne} encoder_fuzzer seeds, "
          f"{nc} color_conversion_fuzzer seeds")


if __name__ == "__main__":
    main()

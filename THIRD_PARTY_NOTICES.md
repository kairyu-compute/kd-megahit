# Third-Party Notices for kd-megahit (SamoyedMeta)

`kd-megahit` (`0.1.0rc1`, internal codename `SamoyedMeta`) is a Kairyu-DNA Apple Silicon ARM64, Linux ARM64, and RAM-budget packaging of upstream `voutcn/megahit` (`r20261126`, commit `80d4ab664e959ac4067e8e4c48d11fa8d9b5819a`).

## Upstream and Bundled Components

1. **MEGAHIT (`v1.2.9` / tag `r20261126`)**
   - Upstream repository: `https://github.com/voutcn/megahit`
   - Pinned release tag / commit: `r20261126` (`80d4ab664e959ac4067e8e4c48d11fa8d9b5819a`)
   - License: GNU General Public License v3.0 (GPL-3.0, see `LICENSE`)
   - Copyright: `Copyright (C) 2014 - 2015 The University of Hong Kong & L3 Bioinformatics Limited` (Dinghua Li et al.)

2. **IDBA modules (vendored in `src/idba/`)**
   - Author: Yu Peng (`ypeng@cs.hku.hk`)
   - License: GPL-2.0+ / GPL-3.0 (compatible with MEGAHIT GPL-3.0)

3. **kseq.h (vendored in `src/sequence/io/kseq.h`)**
   - License: MIT License
   - Copyright: `Copyright (c) 2008, 2009, 2011 Attractive Chaos <attractor@live.co.uk>`

4. **xxHash (vendored in `src/xxhash/`)**
   - License: BSD 2-Clause License
   - Copyright: `Copyright (C) 2012-2016, Yann Collet`

5. **parallel-hashmap (vendored in `src/parallel_hashmap/`)**
   - License: Apache License 2.0 (includes modified work from Abseil C++, `Copyright 2018 The Abseil Authors`)
   - Copyright: `Copyright (c) 2019, Gregory Popovitch`

6. **pprintpp (vendored in `src/pprintpp/`)**
   - License: MIT License
   - Copyright: `Copyright (c) 2016 Jacek Galowicz`

7. **Dynamic Runtime Libraries**
   - `zlib` (`-lz`, zlib License)
   - OpenMP runtime: `libomp` on macOS Apple Clang (Apache-2.0 with LLVM Exception, Homebrew `libomp`) or `libgomp` on Linux GCC (GPL-3.0 with GCC Runtime Library Exception).

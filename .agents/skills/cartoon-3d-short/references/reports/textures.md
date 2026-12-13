# Surface Textures & Measured Palettes (Calibrated to 5 Reference Videos)

All dominant hexes and saturation values below are measured directly from `459` extracted frames (`Workspace/refs_metrics.json`).

## 1. Dominant Palette Hexes & Saturation per Reference Video

| Video | Style | Sat `mean` / `p50` / `p90` | Measured Dominant Hex Swatches (Top Clusters, Non-Black/Non-White) |
| :--- | :--- | :--- | :--- |
| `video1` | Style A (Storm) | `0.255` / `0.178` / `0.478` | `#99a559` (`25.5%` olive grass), `#54565b` (`22.7%` armor/road), `#958a79` (`16.6%` storm sky/mud), `#6d7477` (`14.1%` slate), `#35343a` (`10.7%` dark steel), `#989da4` (`7.2%` light steel), `#5a3623` (`4.5%` cutaway soil) |
| `video2` | Style A (Suburban) | `0.418` / `0.440` / `0.603` | `#4d944d` (`28.3%` lawn), `#366745` (`8.2%` shaded grass), `#784a39` (`6.3%` roofs/earth), `#96c789` (`5.0%` sunlit foliage), `#b77848` (`4.4%` wood fence), `#5d7a8a` (`4.0%` dusk/glass), `#172557` (`2.7%` night sky) |
| `video3` | Style A (Terrarium) | `0.317` / `0.293` / `0.503` | `#a39b89` (`15.2%` pavement/plaster), `#382d3a` (`14.2%` dark purple-slate), `#58737c` (`13.7%` tank glass/wall), `#33465b` (`13.1%` deep tank blue), `#b78c64` (`12.3%` wood/soil), `#664938` (`10.8%` dark wood/bark), `#c3b295` (`6.3%` sandy trim) |
| `video4` | Style A (Habitat) | `0.286` / `0.247` / `0.468` | `#4e6952` (`17.7%` pond/foliage), `#c3b493` (`15.8%` tank bedding/tile), `#958b76` (`13.8%` stone patio), `#6d7883` (`11.6%` fence/slate), `#8a674b` (`11.2%` wood desk/dock), `#769c55` (`9.1%` bright grass), `#664a37` (`7.9%` dark wood) |
| `video5` | Style B (Dollhouse) | `0.387` / `0.362` / `0.679` | `#56484b` (`25.4%` soil/shadowed wood), `#292436` (`15.2%` deep violet bunker), `#426669` (`9.6%` teal bedroom wall), `#5d6a95` (`5.9%` cool blue-violet bounce), `#8595bd` (`4.3%` screen blue glow), `#884929` (`4.3%` warm amber earth/wood), `#897568` (`3.5%` warm tan) |

## 2. Surface Material & Pattern Rules
1. **Clean Flat/Two-Tone Base + Subtle Procedural Detail (`paint.ts`):**
   - **Grass / Turf (`#4d944d`, `#769c55`, `#99a559`):** Broad flat green with small scattered dark-green tuft marks (`video2`, `video4`); never noisy photo grass.
   - **Soil / Earth Cutaway (`#5a3623`, `#664938`, `#56484b`):** Layered earth brown with subtle pebble flecks and thin darker root lines (`video1` f077–084, `video3` front slab, `video5` underground earth).
   - **Wood Planks & Fences (`#b77848`, `#8a674b`, `#b78c64`):** Warm mid-brown boards with `2–3 px` dark tinted plank seams (not pure black) and clean grain streaks.
   - **Steel / Armor / Machinery (`#54565b`, `#6d7477`, `#989da4`):** Matte slate grey with subtle edge rivets/mud splatter (`video1`) and sharp bright highlight bands (`video1` glass/steel).
   - **Style B Acoustic Foam & OSB (`video5`):** Geometric egg-crate pyramid grid (`#5d6a95` / `#292436`) and subtle plywood/OSB flake texture (`#897568`) lit by cool blue-violet vs warm tungsten.
2. **Zero Film Grain:** All textures are crisp vector/Canvas2D painted fields; no procedural film noise overlay.

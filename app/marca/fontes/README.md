# Local fonts

Link the composition with <link rel="stylesheet" href="assets/fonts/fonts.css">.
Copy this whole directory to assets/fonts/ in each self-contained composition.
URLs inside the stylesheet are relative to the stylesheet; there are no network imports.
Load this CSS before identity tokens. Await document.fonts.ready before capture.

- Oswald: normal variable, weights 200-700 (titles).
- Montserrat: normal variable, weights 100-900 (body).
- IBM Plex Mono: normal static, weights 400, 600 and 700 (code).

All families include Portuguese accented Latin characters, verified with fontTools.
No italic faces are included. Use the included weights to avoid synthesized faces.
Each family is distributed under SIL Open Font License 1.1; preserve the three
*-OFL.txt files when redistributing. Original binaries are unmodified; only the
two variable filenames were simplified. The license permits embedding and
redistribution under its terms; do not sell the font files by themselves.

proveniencia.json records the pinned Google Fonts commit, exact download URLs,
SHA-256 hashes, sizes, font versions, axes, and validation results. Fonts follow
the repository Git LFS policy. No commit or push was performed.

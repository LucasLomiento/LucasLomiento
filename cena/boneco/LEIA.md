# De onde saem os bonecos

As imagens de `sprites/` são geradas pelo crate `arte` do [Office](https://github.com/LucasLomiento/escritorio), com um patch
aplicado em `crates/arte/src`:

- **Lucas** (`lucas.png`, `lucas.json`): `lucas.patch` (cabelo, sobrancelha, sorriso, brinco, caneca verde e o jeito de beber) e `exporta.rs`.
- **Visitas** (`visita-XX.png`): `visitas.patch` (só a caneca e o jeito de beber) e `exporta-visitas.rs`. As poses de cada linha estão em `sprites.json`, feito à mão.

Cada `exporta` é um binário que depende do `arte`, do `image` (png) e do `serde_json`, e recebe a pasta de saída.

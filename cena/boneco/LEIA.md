# De onde sai o boneco

`sprites/lucas.png` e `sprites/lucas.json` são gerados pelo crate `arte` do [Office](https://github.com/LucasLomiento/escritorio)
com `lucas.patch` (cabelo, sobrancelha, sorriso, brinco e caneca) aplicado em `crates/arte/src`. O programa que exporta é o
`exporta.rs`: um binário que depende do `arte`, do `image` (png) e do `serde_json`, e recebe a pasta de saída. Cor de pele, cabelo,
roupa e poses ficam nele.

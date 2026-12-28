use arte::aparencia::*; use arte::personagem::*; use image::{Rgba, RgbaImage}; use std::sync::atomic::Ordering::Relaxed;
// nome, pose, direção, item, sentado, quadros (vazio = todos), ms por quadro, fone, sorriso
type P = (&'static str, Pose, Dir, Option<HeldItem>, Option<bool>, &'static [i32], u32, bool, bool);
fn main() {
    let out = std::env::args().nth(1).unwrap();
    let caneca = Some(HeldItem::Coffee); use Pose::*;
    let ps: Vec<P> = vec![
        ("digita", Type, Dir::Up, None, None, &[], 130, true, false), ("senta", Sit, Dir::Up, None, None, &[], 800, true, false),
        ("dorme", Sleep, Dir::Up, None, None, &[], 1300, false, false),
        ("para", Stand, Dir::Down, None, None, &[], 650, false, false), ("para_costas", Stand, Dir::Up, None, None, &[], 650, false, false),
        ("anda_dir", Walk, Dir::Right, None, None, &[], 125, false, false), ("anda_esq", Walk, Dir::Left, None, None, &[], 125, false, false),
        ("anda_baixo", Walk, Dir::Down, None, None, &[], 125, false, false), ("anda_cima", Walk, Dir::Up, None, None, &[], 125, false, false),
        ("caneca_dir", Walk, Dir::Right, caneca, None, &[], 125, false, false), ("caneca_esq", Walk, Dir::Left, caneca, None, &[], 125, false, false),
        ("caneca_baixo", Walk, Dir::Down, caneca, None, &[], 125, false, false), ("caneca_cima", Walk, Dir::Up, caneca, None, &[], 125, false, false),
        ("segura", Stand, Dir::Down, caneca, None, &[], 650, false, false), ("sobe", Drink, Dir::Down, caneca, None, &[0], 900, false, false), ("gole", Drink, Dir::Down, caneca, None, &[1], 900, false, false),
        ("alonga", Stretch, Dir::Down, None, None, &[], 800, false, false), ("usa", Use, Dir::Up, None, None, &[], 380, false, false),
        ("carinho", Use, Dir::Left, None, None, &[], 420, false, false), ("acena", RaiseHand, Dir::Down, None, Some(false), &[], 260, false, true),
        ("cama", Stand, Dir::Down, None, None, &[0], 900, false, false), ("joga", Game, Dir::Down, Some(HeldItem::Controller), Some(true), &[], 170, false, false),
    ];
    let ap = |ac: &str, cor: &str| {
        let p = AppearanceParts::do_json(&serde_json::json!({"skin":"#efc2a0","hair":"#2b2322","hairStyle":"curly","eyes":"#4a2f22","top":"#25252d","topAccent":"#25252d",
            "topStyle":"tshirt","bottom":"#46618c","bottomStyle":"pants","shoes":"#ececec","accessory":ac,"accessoryColor":cor,"facialHair":"stubble"})).unwrap();
        aparencia_da_semente(7, Some(Look::M), false, Some(&p))
    };
    let (brinco, liso, fone) = (ap("earrings", "#ffffff"), ap("none", "#ffffff"), ap("headphones", "#f1efe9"));
    let mut im = RgbaImage::new(CHAR_W as u32 * 4, CHAR_H as u32 * ps.len() as u32);
    let mut idx = serde_json::Map::new();
    for (l, (nome, pose, dir, held, seated, qs, ms, f, sorri)) in ps.iter().enumerate() {
        let todos: Vec<i32> = (0..pose.quadros()).collect(); let qs: &[i32] = if qs.is_empty() { &todos } else { qs };
        SORRISO.store(*sorri, Relaxed); SONO.store(*nome == "cama", Relaxed);
        let a = if *f { &fone } else if *dir == Dir::Left { &liso } else { &brinco };
        for (k, q) in qs.iter().enumerate() {
            let s = desenhar_personagem(&PedidoQuadro { aparencia: a, dir: *dir, pose: *pose, frame: *q, held: *held, seated: *seated, costume: None });
            for y in 0..s.buf.h { for x in 0..s.buf.w {
                let i = ((y * s.buf.w + x) * 4) as usize; let d = &s.buf.data[i..i + 4]; let px = x + CHAR_AX - s.ax;
                if d[3] > 0 && (0..CHAR_W).contains(&px) { im.put_pixel((k as i32 * CHAR_W + px) as u32, (l as i32 * CHAR_H + y) as u32, Rgba([d[0], d[1], d[2], d[3]])); }
            }}
        }
        idx.insert(nome.to_string(), serde_json::json!({"linha": l, "quadros": qs.len(), "ms": ms}));
    }
    im.save(format!("{out}/lucas.png")).unwrap();
    std::fs::write(format!("{out}/lucas.json"), serde_json::to_string(&idx).unwrap()).unwrap();
}

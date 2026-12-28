use arte::aparencia::*; use arte::personagem::*; use image::{Rgba, RgbaImage};
fn main() { let out = std::env::args().nth(1).unwrap(); use Pose::*;
 let ps: Vec<(Pose, Dir, Option<HeldItem>, Option<bool>)> = vec![(Stand, Dir::Down, None, None), (Walk, Dir::Right, None, None), (Walk, Dir::Left, None, None), (RaiseHand, Dir::Down, None, Some(false)),
  (Drink, Dir::Down, Some(HeldItem::Coffee), None), (Sit, Dir::Down, None, None), (Stand, Dir::Up, None, None), (Talk, Dir::Down, None, Some(false))];
 for n in 0..24u32 { let a = aparencia_da_semente(hash32(&format!("visita-{n}")), None, false, None);
  let mut im = RgbaImage::new(96, 34 * ps.len() as u32);
  for (l, (pose, dir, held, seated)) in ps.iter().enumerate() { for f in 0..pose.quadros() {
   let s = desenhar_personagem(&PedidoQuadro { aparencia: &a, dir: *dir, pose: *pose, frame: f, held: *held, seated: *seated, costume: None });
   for y in 0..s.buf.h { for x in 0..s.buf.w { let i = ((y * s.buf.w + x) * 4) as usize; let d = &s.buf.data[i..i + 4]; let px = x + CHAR_AX - s.ax;
    if d[3] > 0 && (0..24).contains(&px) { im.put_pixel((f * 24 + px) as u32, (l as i32 * 34 + y) as u32, Rgba([d[0], d[1], d[2], d[3]])); } } } } }
  im.save(format!("{out}/visita-{n:02}.png")).unwrap(); } }

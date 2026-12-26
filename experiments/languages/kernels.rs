use std::ffi::{c_char, c_void};
use std::slice;

#[no_mangle]
unsafe extern "C" fn tiles(
    a: *const u32,
    na: usize,
    b: *const u32,
    nb: usize,
    width: usize,
    mask: *mut u32,
    count: usize,
) {
    let a = slice::from_raw_parts(a, na);
    let b = slice::from_raw_parts(b, nb);
    let mut base = 0;
    for out in slice::from_raw_parts_mut(mask, count) {
        let mut delta = 0;
        for y in 0..32 {
            let row = base + y * width;
            let left = &a[row..row + 32];
            let right = &b[row..row + 32];
            for x in 0..32 {
                delta |= left[x] ^ right[x];
            }
        }
        *out = u32::from(delta != 0);
        base += 32;
        if base % width == 0 {
            base += 31 * width;
        }
    }
}

#[no_mangle]
unsafe extern "C" fn lookup(nodes: *const u32, n: usize, role: u32, name: u32) -> usize {
    let nodes = slice::from_raw_parts(nodes, n);
    for (i, node) in nodes.chunks_exact(2).enumerate() {
        if node[0] == role && node[1] == name {
            return i;
        }
    }
    n / 2
}

type Session = *mut c_void;
type Text = *const c_char;
extern "C" {
    fn md_wait(s: Session, after: u64, timeout: u32, gen: *mut u64) -> i32;
    fn md_probe(s: Session, role: Text, name: Text, value: Text) -> i32;
    fn md_send(
        s: Session,
        gen: u64,
        op: i32,
        role: Text,
        name: Text,
        value: Text,
        x: i32,
        y: i32,
        x2: i32,
        y2: i32,
    ) -> i32;
}

#[no_mangle]
unsafe extern "C" fn dispatch_one(s: Session) -> i32 {
    let (mut gen, mut next) = (0, 0);
    let role = c"textbox".as_ptr();
    let name = c"Filter".as_ptr();
    let new = c"new".as_ptr();
    let r = md_wait(s, 0, 0, &mut gen);
    if r != 1 {
        return r;
    }
    let r = md_probe(s, role, name, c"old".as_ptr());
    if r != 1 {
        return r;
    }
    let r = md_send(s, gen, 2, role, name, new, 0, 0, 0, 0);
    if r != 1 {
        return r;
    }
    if md_wait(s, gen, 0, &mut next) != 1 || next <= gen {
        return -2;
    }
    if md_probe(s, role, name, new) != 1 {
        return -2;
    }
    1
}

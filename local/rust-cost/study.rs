use std::{hint::black_box, time::Instant};

#[derive(Clone, Copy)]
#[repr(C)]
pub struct Row {
    owner: u32,
    offset: u32,
    length: u32,
    role: u16,
    flags: u16,
}
const _: () = assert!(size_of::<Row>() == 16);

unsafe extern "C" {
    fn cpp_scan(rows: *const Row, n: usize, pool: *const u8, bytes: usize) -> i32;
    fn usage(rss: *mut i64) -> i64;
}

fn cpp(rows: &[Row], pool: &[u8]) -> i32 {
    // SAFETY: matching repr(C), initialized slices live through the synchronous
    // read-only call. C++ does no pointer arithmetic on an empty slice.
    unsafe { cpp_scan(rows.as_ptr(), rows.len(), pool.as_ptr(), pool.len()) }
}

#[inline(always)]
fn scan<const MODE: u8>(rows: &[Row], pool: &[u8]) -> i32 {
    if rows.is_empty() || rows.len() > 4096 || pool.len() > 1048576 {
        return -1;
    }
    let mut found = 0;
    for (i, r) in rows.iter().enumerate() {
        if r.owner != 42 || r.flags > 1 {
            return -1;
        }
        let start = r.offset as usize;
        let len = r.length as usize;
        let label = if MODE == 0 {
            let Some(end) = start.checked_add(len) else {
                return -1;
            };
            let Some(label) = pool.get(start..end) else {
                return -1;
            };
            label
        } else {
            if start > pool.len() || len > pool.len() - start {
                return -1;
            }
            if MODE == 1 {
                &pool[start..start + len]
            } else {
                // SAFETY: short circuit protects subtraction, then len <=
                // pool.len() - start proves start <= start+len <= pool.len()
                // without wrap. Same immutable slice, including empty ranges.
                unsafe { pool.get_unchecked(start..start + len) }
            }
        };
        if r.role == 7 && label == b"Continue" {
            if found != 0 || r.flags != 0 {
                return -1;
            }
            found = (i + 1) as i32;
        }
    }
    found
}

#[no_mangle]
pub fn safe_get(r: &[Row], p: &[u8]) -> i32 {
    scan::<0>(r, p)
}
#[no_mangle]
pub fn safe_index(r: &[Row], p: &[u8]) -> i32 {
    scan::<1>(r, p)
}
#[no_mangle]
pub fn unchecked(r: &[Row], p: &[u8]) -> i32 {
    scan::<2>(r, p)
}

type Kernel = fn(&[Row], &[u8]) -> i32;
const KERNELS: [Kernel; 4] = [safe_get, safe_index, unchecked, cpp];

fn fixture(n: usize) -> (Vec<Row>, Vec<u8>) {
    let mut pool = Vec::with_capacity(n * 8);
    let rows = (0..n)
        .map(|i| {
            let offset = pool.len() as u32;
            let hit = i == n / 2;
            pool.extend_from_slice(if hit { b"Continue" } else { b"Continux" });
            Row {
                owner: 42,
                offset,
                length: 8,
                role: if hit || i % 4 == 1 { 7 } else { 2 },
                flags: 0,
            }
        })
        .collect();
    (rows, pool)
}

fn resources() -> (i64, i64) {
    let mut rss = 0;
    // SAFETY: writable i64 for the duration of usage.
    let cpu = unsafe { usage(&mut rss) };
    assert!(cpu >= 0);
    (cpu, rss)
}

fn main() {
    let mut args = std::env::args()
        .skip(1)
        .map(|s| s.parse::<usize>().unwrap());
    let k = KERNELS[args.next().unwrap()];
    let n = args.next().unwrap();
    assert!(matches!(n, 64 | 4096));
    let (mut r, mut p) = fixture(n);
    if args.next().unwrap() == 1 {
        p.clear();
        let mut state = 17u32;
        for (i, row) in r.iter_mut().enumerate() {
            state = state.wrapping_mul(1664525).wrapping_add(1013904223);
            row.offset = p.len() as u32;
            if i == n / 2 {
                p.extend_from_slice(b"Continue");
            } else {
                row.length = state >> 27;
                row.role = ((state >> 17) % 10) as u16;
                p.resize(p.len() + row.length as usize, b'x');
            }
        }
    }
    let expected = (n / 2 + 1) as i32;
    let f = black_box(k);
    for count in [1, 32768 / n, 2097152 / n] {
        let (base, _) = resources();
        let t = Instant::now();
        for _ in 0..count {
            assert_eq!(f(black_box(&r), black_box(&p)), expected);
        }
        let elapsed = t.elapsed().as_nanos();
        let (end, rss) = resources();
        if count != 32768 / n {
            println!("{count},{elapsed},{},{rss}", end - base);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn check(r: &[Row], p: &[u8], want: i32) {
        for (i, f) in KERNELS.iter().enumerate() {
            assert_eq!(f(r, p), want, "kernel {i}");
        }
    }
    #[test]
    fn guards() {
        for n in [1, 64, 4096] {
            let (r, p) = fixture(n);
            check(&r, &p, (n / 2 + 1) as i32);
        }
        let (mut r, p) = fixture(4097);
        check(&r, &p, -1);
        check(&[], &p, -1);
        r.truncate(3);
        check(&r, &vec![0; 1048577], -1);
        check(&r, &p, 0);
        r[0].role = 7;
        check(&r, b"ContinueContinuxContinux", 1);
        r[1].offset = 0;
        check(&r, b"ContinueContinuxContinux", -1);
        r[1].role = 2;
        r[0].flags = 1;
        check(&r, b"ContinueContinuxContinux", -1);
        r[0].flags = 0;
        for field in 0..4 {
            let mut bad = r.clone();
            match field {
                0 => bad[2].offset = u32::MAX,
                1 => bad[2].length = u32::MAX,
                2 => bad[2].owner = 0,
                _ => bad[2].flags = 2,
            }
            check(&bad, b"ContinueContinuxContinux", -1);
        }
    }
    #[test]
    fn range_edges() {
        let p = b"xContinue";
        for bytes in 0..=9 {
            for offset in (0..=10).chain([u32::MAX]) {
                for length in (0..=10).chain([u32::MAX]) {
                    let r = Row {
                        owner: 42,
                        offset,
                        length,
                        role: 7,
                        flags: 0,
                    };
                    let want = if u64::from(offset) + u64::from(length) > bytes as u64 {
                        -1
                    } else if offset == 1 && length == 8 {
                        1
                    } else {
                        0
                    };
                    check(&[r], &p[..bytes], want);
                }
            }
        }
    }
}

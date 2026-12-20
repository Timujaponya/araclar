// Ölçümde en yavaş çıkan CPU işlemi (satır farkı) için sıfır bağımlılıklı Rust çekirdeği (Y99).
// Girdi (stdin): "<eski>\0<yeni>"  ·  Çıktı (stdout): "<im>\t<satir>" satırları.
use std::io::{self, Read};

fn fark_satirlari(a: &[&str], b: &[&str]) -> Vec<(char, String)> {
    let (n, m) = (a.len(), b.len());
    let mut dp = vec![vec![0usize; m + 1]; n + 1];
    for i in (0..n).rev() {
        for j in (0..m).rev() {
            dp[i][j] = if a[i] == b[j] {
                dp[i + 1][j + 1] + 1
            } else {
                dp[i + 1][j].max(dp[i][j + 1])
            };
        }
    }
    let (mut i, mut j) = (0, 0);
    let mut sonuc = Vec::new();
    while i < n && j < m {
        if a[i] == b[j] {
            sonuc.push((' ', a[i].to_string()));
            i += 1;
            j += 1;
        } else if dp[i + 1][j] >= dp[i][j + 1] {
            sonuc.push(('-', a[i].to_string()));
            i += 1;
        } else {
            sonuc.push(('+', b[j].to_string()));
            j += 1;
        }
    }
    while i < n {
        sonuc.push(('-', a[i].to_string()));
        i += 1;
    }
    while j < m {
        sonuc.push(('+', b[j].to_string()));
        j += 1;
    }
    sonuc
}

fn main() {
    let mut girdi = String::new();
    io::stdin().read_to_string(&mut girdi).unwrap_or(0);
    let mut parcalar = girdi.splitn(2, '\0');
    let eski: Vec<&str> = parcalar.next().unwrap_or("").lines().collect();
    let yeni: Vec<&str> = parcalar.next().unwrap_or("").lines().collect();
    for (im, satir) in fark_satirlari(&eski, &yeni) {
        println!("{im}\t{satir}");
    }
}

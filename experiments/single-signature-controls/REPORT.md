# leanXMSS・leanSPHINCS 各1署名の実証明計測

2026-12-15 JST、元の FAEST ホスト `adust` で各1署名を別々に実行・証明生成し、保存した証明を別プロセスで検証した。両方式とも成功。各1回のみ、ウォームアップ証明なし、直列実行。元の測定時は FAEST の追加計測、上流変更、公開は行っていない。今回の公開で長時間ジョブは再実行していない。

| 方式 | VM ステップ | 単独実行 | 証明生成 wall | 証明プロセス最大 RSS | 保存証明 | 保存後の検証 | 判定 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| leanXMSS | 18,056 | 7.966 ms | 4.652244 s | 188.012 MiB | 223,872 B | 28.074 ms | accepted |
| leanSPHINCS | 21,081 | 9.130 ms | 7.157278 s | 187.551 MiB | 232,736 B | 29.520 ms | accepted |

正確な整数値は [results.csv](results.csv)、測定条件と SHA256 は [provenance.json](provenance.json)、実行コマンドは [commands.txt](commands.txt)。証明本体は [XMSS](xmss/proof.bin) と [SPHINCS](sphincs/proof.bin)。公開入力・ソース・生ログ・資源記録も同じディレクトリに保存した。

## 測定範囲

- 単独実行は `cpu::execute` の monotonic wall 時間。入力変換・guest コンパイルを含まない。実行と証明のステップ数が一致し、未書込みセル参照は0。
- 証明生成は `StableProver::prove` 1回の wall 時間で、その内部の再実行を含む。直前の単独実行、aggregate の事前処理、guest コンパイル、ファイル保存・検証は含まない。FAEST ハーネスと同じ区切りである。
- 保存後の検証は別プロセスの `AggregateProof::verify`。公開入力から独立に期待 claim を構成し、ディスクの証明を読み直す。deferred bytecode claim の検査を含み、コンパイル・読込み・負例は含まない。
- 最大 RSS は証明プロセス全体の `wait4.ru_maxrss`。コンパイルと単独実行も含むため、証明処理だけのピークとは限らない。10 ms ごとの `/proc` HWM 観測値も CSV に併記した。HWM はそれぞれ197,173,248 B／197,152,768 Bで、wait4値とわずかに異なる。
- 証明側プロセス全体は7.490872 s／10.765902 s、検証側全体は2.892986 s／3.179057 s。コールド guest コンパイルは証明側2.816627 s／3.581333 s、検証側2.845437 s／3.126272 s。各値は包含関係があり、単純合算しない。

## ホスト・実行制限

CPU は AMD Ryzen 9 PRO 8945HS、8 cores／16 logical CPUs、RAM 65,081,446,400 B、Linux 7.2.15+kali-amd64、glibc 2.43。元実験のローカル `out/machine.json` と CPU・RAM・OS・rustc を照合した。元の記録には hostname、machine-id の SHA256、boot ID があったが、公開時に machine-id と boot ID は除外した。過去の記録に machine-id はなく、ハードウェア固有 ID 同士の照合はできない。

| 制限・観測 | leanXMSS | leanSPHINCS |
| --- | ---: | ---: |
| 開始直前の MemAvailable | 44,587,110,400 B（41.525 GiB） | 43,113,721,856 B（40.153 GiB） |
| 実行中の最小 MemAvailable | 44,155,248,640 B | 42,836,922,368 B |
| ケース全体の cgroup peak | 202,240,000 B | 201,240,576 B |
| cgroup swap peak／OOM kill | 0 B／0 | 0 B／0 |
| systemd service runtime | 10.502 s | 14.061 s |

各ケースおよび証明・検証の開始前に、空きメモリ40 GiB以上、`memory.max=34359738368`、`memory.swap.max=0`、`RuntimeMaxSec=900`、`TimeoutStopSec=1`、`KillMode=control-group` を確認した。900秒は証明と保存後検証を合わせたケース全体の制限。`TasksMax=2` は監視プロセス1本と計測プロセス1本を許し、計測プロセスの追加スレッド・子プロセスを制限する。prover 設定と観測はいずれも1スレッド。排他ロックと monotonic 時刻で直列性を確認した。

ホスト全体の swap は有効のままだが、計測 cgroup では禁止し、使用量0を確認した。ホストは専有せず、別の Lean ビルドなどが動いていた。単一試行であり、wall 時間に負荷・周波数・grinding の影響がある。

## 一致条件と避けられない差

- leanFAEST の調査基点は merge `3791fd9`。固定 leanVM は `05d8a464e96ee79132fdfc3ca9323ea6b427f76f`、作業ツリーは前後とも clean。Rust は `nightly-2026-08-18`、rustc `1.100.0-nightly (8fa1c96cf 2026-08-17)`、LLVM 23.1.0。
- FAEST と同じ stable prover、低メモリモード無効、release opt-level 3、thin LTO、codegen-units=1、generic CPU target、Rust system/glibc allocator。`RUSTFLAGS` と `RUSTC_WRAPPER` は空。実際の rustc コマンドと fingerprint で追加 CPU flags がないことを確認した。元 lockfile と共有する依存パッケージの version/source/checksum はすべて一致した。
- log-inverse-rate=1（rate 1/2）、protocol version 7、固定された125-bit round-by-round target と grinding 設定を使用。方式別のパラメータやハッシュ、ISA は変更していない。サイズ由来の証明パラメータは異なり、今回の stack log=20 に対する WHIR queries は `[219,55,33,27]`、FAEST の log=30 は `[218,55,32,23,18,15]`。これは同じ導出規則による差で、同じ証明形状ではない。
- 各入力は元の公開 signer cache の先頭1レコードのみ。XMSS は pk 36 B／message 36 B／signature 1,894 B、SPHINCS は36 B／36 B／5,646 B。native 検証に通った同じ署名を guest が検証した。鍵生成・署名生成は計測していない。
- **XMSS はベンチ用の枝刈り鍵由来**。葉範囲 `0xB2D05EF8..=0xB2D05F07`、今回の葉は `0xB2D05EF8`。上流の `pruned` の説明どおり、全葉範囲を生成した仕様上の公開鍵とは異なる。検証器が受理する実署名のコストであり、全仕様の鍵生成・寿命・安全性を検証した結果ではない。
- 両証明の公開主張は1つの `(pubkey, message)` の署名存在で、具体的な署名バイトや XMSS の葉番号を公開主張には含めない。FAEST は `pk || message || signature` に SHAKE128 binding を持つ。従って公開主張の強さ・対象は同一ではない。
- 追加署名、child proof、blob はすべて0。最小署名バッチへの水増しはない。ただし統一 guest の408,205命令は524,288行に、使用メモリ18,932／25,447セルは32,768セルにパディングされる。Keccak は XMSS 122 steps に最小512行、SPHINCS 838 steps に1,024行を使う。
- stack の論理領域は両方 `2^20` words。実際にコミットする lane 丸め後の列は851,968／917,504 wordsで、残りのゼロ末尾はエンコード・ハッシュしない。保存証明は raw VM proof 223,488／232,352 B に384 Bの deferred claim を加えたもの。公開 claim 89 Bは別ファイル。

## 負の対照と FAEST の既存記録

各方式で、同じ署名に対する message[0] の1-bit改変を native 検証が拒否した。保存証明に対しても、期待公開 claim の message[0] 改変と証明最終バイトの1-bit改変をそれぞれ拒否した。後者2つは実証明検証器による負の対照であり、native 署名検証のみの結果ではない。

既存 [em128f 記録](../em128f/REPORT.md) の32 GiB試行は44,310,496ステップ、単独実行11.313124454 s、試行全体896.773738901 sで OOM、完全な証明は未生成だった。これを今回再実行していない。完全な FAEST proof の検証時間・証明サイズは比較できず、失敗までの試行時間を成功した proving 時間として扱わない。既存 experimental prover の単署名ログや500件バッチからの外挿は使用していない。

## 再現・検証状況

`commands.txt` に実際の build/case コマンドを保存した。再現時は結果を上書きせず、source、manifest、lockfile、runner、各 fixture/message だけを新しい実験ディレクトリへコピーする。公開版の Cargo path 依存は `.deps/leanvm` を指す。固定リビジョンの取得と保存済み証明の検証手順は [README](README.md) にある。`run-case.sh` は revision と clean 状態を確認し、完了済みケースの再実行を marker で拒否する。

release build、両実証明、別プロセス検証、負の対照、CSV と資源記録の整合性検査が通った。追加の証明生成はしていない。測定時には commit・push・PR を作成しなかった。今回の公開チェックとレビュー状況は [公開記録](../aes128-instruction/full-exec/PUBLICATION.md) を参照。独立レビュー／Pi panel 承認を受けたとは主張しない。

# Changelog

STB-KITの利用者に影響する重要な変更を記録します。

STB-KITのバージョンについての考え方は[COMPATIBILITY](COMPATIBILITY.md)に従います。

## [Unreleased]

### Breaking

- なし

### Added

- v2.0.2->v2.1.0のupgradeで下記に対応
  - RC(およびSRC)柱断面配筋矩形・同一（寄せ筋、2段筋、副主筋、幅止め筋の本数を除く）
  - RC(およびSRC)柱断面配筋円形・同一（幅止め筋の本数を除く）
  - RC(およびSRC)梁断面配筋・同一（寄せ筋、副主筋、幅止め筋の本数を除く）
  - RCスラブ断面配筋
  - RC基礎断面配筋・連続
  - 既製コンクリート杭断面形状

### Changed

- v2.0.2->v2.1.0のupgradeで、不要な警告メッセージが出ていたのを削除。
- ジオメトリ変換時の鉄骨がない場合のエラーメッセージを、鉄骨が必須の場合WARNING、必須でない場合はINFOで出すように変更

### Deprecated

- なし

### Removed

- なし

### Fixed

- なし

### Security

- なし

## [0.1.0b11]

### Fixed

- from_dictでの読み込み時に不足していたバリデーションを追加
- 整数列挙型の属性の読み込み、書き出し、upgradeに失敗する不具合を修正
- ratioのvalidateエラーメッセージが、判定と不整合（0より大きく1より小さいが、以上・以下になっていた）だったので、メッセージを修正（バリデーション結果は変わりません）
- dump,dumps時に、出力前スキーマチェックが引数で指定したreporterに記録されない不具合を修正
- v2.0.2->v2.1.0のupgradeで、SRCの梁レベルが省略されていた際に、v2.1.0側で図心位置に来るように修正
- v2.0.2->v2.1.0のupgradeで、梁の断面切り替え位置が節点からの距離になっていたので、始端基準点からの距離に修正。
- v2.0.2->v2.1.0のupgradeで、終端にハンチがある場合に切り替え位置が正しく設定されなかった不具合を修正

## [0.1.0b10]

### Added

- validationでコンクリート強度が定義されているか、コンクリート強度の書式チェックを追加

### Changed

- IFC変換の部材階所属の既定をコンクリート強度に基づく判定に変更し、見下げ図相当の判定を`--looking-down`で指定できるように変更
- セッター及びコンストラクタで、コンクリート強度の書式チェックを追加
- MembershipRepositoryの引数名などを変更

### Fixed

- view, PLY変換時に角形鋼管が空洞にならない不具合を修正
- v2.0.2->v2.1.0のupgradeで、小梁の断面切り替え位置が引き継がれない不具合を修正
- v2.0.2->v2.1.0のupgradeで、コンクリートのドロップハンチに対応
- リポジトリのスタブの更新漏れを修正

## [0.1.0b9]

### Breaking

- データモデルのコンストラクタに渡した値を、セッターと同様にチェックするように変更
  - 不正値を渡すと、例外（`SchemaError`・`TypeMismatchError`）になる（これまでは検査されずに設定されていた）
  - 実数の属性に`int`を渡すと`TypeMismatchError`になる
  - 列挙型の属性に文字列を渡すと、セッターと同じく列挙型に変換して保持する（これまでは文字列のまま保持）
  - 子要素リストにリストでない値を渡すと`TypeError`になる（これまでは設定され、バリデーション時に`AssertionError`となっていた）
  - 要素にない名前の引数を渡すと`TypeError`になる（これまでは無視されていた）
  - Noneを渡した引数は、これまでどおり未設定扱い
- データモデルの子要素に、そのフィールドの型でない要素を設定すると`TypeError`になるように変更。
  - これまでは設定でき、XSD違反のXMLが書き出されていた

### Added

- validationで、double型の無限大、NaNの対応を追加。monolist_length型のバリデーションにも対応。

### Changed

- validationでStbNodeのkindがON_GRIDまたはOTHER以外の場合にid_memberが必須、ON_GRIDの場合はid_memberを指定しないことをチェックするように変更
- データモデルの要素を引数なしで生成する処理の高速化（読み込みの高速化）

### Fixed

- バリデーション結果の誤記修正（不整値→不正値）
- テーパースラブがある場合にupgrade,IFC変換等がエラーになる不具合を修正
- dump時にINF、-INF、NaNを正しい表記で出力するよう修正
- dump時に指数表記の浮動小数点数を固定小数点表記で出力するよう修正
- v2.0.2からのupgradeで、大梁の継手・ハンチ位置から求めた切替位置が0以下になる場合に、不正な値のまま切替位置を作成していたので、errorを記録し、その大梁の切替位置を作成しないように変更

## [0.1.0b8]

### Added

- ST-BridgeからIFCへの変換で、壁・スラブの開口をIfcOpeningElement(IfcRelVoidsElement)として出力するように変更。

### Changed

- validateで、不正値の場合にnullであるというメッセージになっているのを、不正値であるというメッセージに変更
- データモデルで新しく値を設定したら、診断用に保持している不正値を削除する仕様に変更
- validateにboolean、GUIDの書式チェックを追加
- IFC,PLY変換で、デッキスラブの板厚にトップコンクリート厚さを採用するように変更

### Fixed

- IFC変換時に、T型鋼の成とフランジ幅が逆になっていた不具合を修正
- upgrade時に、壁開口のGUIDが重複する場合がある不具合を修正

## [0.1.0b7]

### Fixed

- v2.0.2からのupgradeやIFC、PLY変換で、SRC梁の鉄骨断面のオフセットが正しく引き継がれるように修正
- v2.0.2からのupgradeで、S梁・SRC梁のハンチ・5種類断面の変換時に、S断面とSRC断面で同じ断面IDがある場合に生じる不具合を修正
- 省略可能な単一子要素にNoneを設定できない不具合を修正

## [0.1.0b6]

### Breaking

- `StBridgeElement.iter_descendants()`の`include_self`が`min_depth`で対応可能であるため、廃止しました。`include_self=True`を指定していた箇所は、`min_depth=0`に置き換えることで同じ挙動になります。デフォルト（指定していない場合）の挙動は変わりません。

### Added

- `StBridgeElement.iter_descendants()`に深さの下限を指定する`min_depth`を追加
- CLIのconvertのオプションに`--looking-up`オプションを追加
- ST-BridgeからIFCへの変換で通り心を出力

### Changed

- IFC変換時に、部材がST-Bridgeで定義された階に所属するように修正

### Fixed

- 組立角型鋼管の大梁の表示不具合を修正

## [0.1.0b5]

### Added

- `StBridgeElement.iter_descendants()`を追加
- バリデーションにST-Bridgeの参照チェックを追加
- v2.0.2、v2.1.0、v2.1.1の参照解決対象を計算編,ExtObject,内容内以外の全要素に拡張

### Fixed

- スラブのジオメトリ変換に失敗した場合に当該スラブをスキップし、変換全体が停止しないよう修正
- ジオメトリ変換時に開口のある壁とスラブで同じidがある場合に、スラブの開口が壁についてしまう不具合を修正

## [0.1.0b4]

### Added

- ネイティブ拡張パッケージ`stbkit-native`を公開
- stbkitのオプション依存`stbkit[native]`を追加
- CLIに`view`コマンドを公開
- `stbkit.api.experimental`に`view`を公開
- 対応バージョンにPython 3.15を追加

### Changed

- stbkitのオプション依存`stbkit[full]`に`stbkit-native`を追加

### Fixed

- メッシュの三角形分割の不具合を修正(既存のIFC,PLY変換には影響なし)
- ifcopenshellのバージョン0.9に更新した際にIFCからPLYへの変換でエラーが出る問題を修正

## [0.1.0b3]

### Added

- `stbkit.api.experimental` に `Reporter`, `CollectingReporter`, `ReportingResult`, `ReferenceElementNotFoundError` を公開

## [0.1.0b2]

### Fixed

- IFC,PLY変換で壁・スラブの板厚が不明の際の既定値10mmに対し、mへの単位変換が二重にされてしまい、0.01mmになっていた問題を修正

## [0.1.0b1]

### Added

- CLIのsummaryコマンドを公開
- CLIのupgradeコマンドを公開

### Changed

- 開発ステータスをアルファ版からベータ版へ変更

### Fixed

- ST-Bridge v2.0.0が読み込めない問題を修正
- ST-Bridge v2.0.0からv2.0.2以降へ更新できない問題を修正
- stbkit.api.__all__の誤記を修正
- 空のXML要素で最小回数が1以上である要素が書き出し時に削除される問題を修正

## [0.1.0a9]

### Added

- ST-Bridgeを扱う基本APIを公開
- ST-Bridgeのバリデーション機能を公開
- ST-BridgeからPLY・IFCへの変換機能を公開
- XML差分比較機能を公開
- CLIの基本機能を公開

Copyright 2026 TAISEI CORPORATION

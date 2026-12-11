# ST-BridgeからIFCへの変換仕様

このページは、STB-KITのST-BridgeからIFCへの変換仕様を整理したものです。

## 変換のフロー

ST-BridgeからIFCの変換処理は最新版のST-Bridgeからの変換のみ実装しています。

そのため、最新版ではないST-Bridgeを変換する際は、まず、ST-Bridgeを最新版へ変換する処理を行ってからIFCに変換します。

## 空間の対応

ST-Bridgeから生成した部材は、次の空間へ配置します。

- IfcProject
- IfcSite (name="Site")
- IfcBuilding (name="Building")
- IfcBuildingStorey (nameはST-Bridgeで階が定義されている場合は階名、定義がない場合は`undefined`)
- 各部材エンティティ

IfcProject.nameはStbCommonのproject_nameとします。

ST-Bridgeに階の定義がある場合、階に対応したIfcBuildingStoreyを生成します。
部材は、コンクリート強度の階所属判定で配置階を決定します(コンクリート強度の所属階の定義は ST-Bridge v2.1.1仕様書 4.4.1節にあります)。
階所属を見下げ図相当または見上げ図相当にする場合は、CLIの`--looking-down`または`--looking-up`を指定します。

階に所属できない要素は、"undefined"階に配置されます。

ST-Bridgeに階の定義がない場合、すべての要素が"undefined"階に配置されます。

階の定義がなく、変換された部材もない場合は、通り心は"undefined"階に配置されます。通り心もない場合は、階は生成しません。

### 通り心の変換

通り心は生成した最初の階(ST-Bridge上で最初に定義された階)に配置します。

ST-Bridgeの平行軸（`StbParallelAxes`）をIFCの`IfcGrid`として出力します。`StbParallelAxes`から2つの組み合わせを選び、そのペアで`IfcGrid`を作成し、`StbParallelAxis`を`IfcGridAxis`に対応させます。`StbParallelAxes`の`group_name`は`IfcGrid.Name`、`StbParallelAxis`の`name`は`IfcGridAxis.AxisTag`に設定します。

全て異なる方向の平行軸が奇数個の場合などは、1つ`WAxes`をもつ`IfcGrid`を作成します。

`IfcGrid`は`UAxes`と`VAxes`が必須であり、UとVは平行でない必要があります。そのため、平行軸が1つしかないか、平行軸でangleが平行な軸が多い場合は、UとVの組み合わせをうまく作れないため、IfcGridを作成できない場合があります。

IFCでは通り心は端点を定義する必要があるため、節点のXY座標範囲をもとに、余白をとって線を配置しています。この処理のため、節点が近くに存在しない通り心は変換できません。

## 変換の原則

現在のIFC変換の用途は他分野BIMとの整合確認、干渉チェック等を想定しています。そのため、現状は外形変換のみの実装となっています（細かい属性や配筋情報は変換しない）。

基本的にはST-Bridgeの1つの要素はIFCの1つのエンティティに対応させ、ST-BridgeのguidとIFCのGlobalIdを対応させます。
これにより、IFCの対応するST-Bridge要素やその属性を参照しやすくします。

## ST-Bridge要素とIFCエンティティの対応

部材種別の対応は次のとおりです。

| ST-Bridge部材 | IFCクラス |
| --- | --- |
| StbColumn, StbPost, StbFoundationColumn | IfcColumn |
| StbGirder, StbBeam, StbStripFooting, StbParapet | IfcBeam | 
| StbBrace | IfcMember | 
| StbWall | IfcWall | 
| StbSlab | IfcSlab |
| StbFooting | IfcFooting |
| StbPile | IfcPile |

既定では、StbOpenArrangementはIfcOpeningElementとし、StbWallまたはStbSlabに対応するIfcWall, IfcSlabにIfcRelVoidsElementで紐づけます。
StbOpenArrangementのguidはIfcOpeningElementのGlobalIdに対応させます。

SRC,CFTについては、親をIfcElementAssemblyとし、子部材をIfcRelAggregatesで関連付けます。
そのため、guidの対応はIfcColumnなどではなく、IfcElementAssemblyが対応します。
guidは一意である必要があることから、IfcColumnなどの子部材のGlobalIdは新規生成します。

PythonAPIから利用する場合は、SRCとCFTの出力形式を指定できます。`ConvertOptionStbToIfc`の`src_output_mode`と`cft_output_mode`で指定します。`RC_ONLY`ではコンクリート形状のみ、`STEEL_ONLY`では鉄骨形状のみを単一部材として出力し、そのGlobalIdにST-Bridgeのguidを対応させます。`RC_AND_STEEL`は上記の既定の挙動です。

下記要素は変換非対応のため、IFCのエンティティが作られません。

- StbIsolatingDevice
- StbDampingDevice 
- StbFrameDampingDevice
- StbPenetrationArrangement
- StbJointArrangement
- StbPanelZoneArrangement
- StbConnectionArrangement

## 幾何表現の対応

### 線材（柱・梁・ブレース・杭・基礎など）

- 断面が単一かつ始端終端で同形状、回転指定なし: 押し出し形状(SweptSolid)
- 断面切替や形状変化あり: 押し出しで表現できないためメッシュ表現(Tessellation)
- 断面がうまく取得できなかった場合: 10mm角の仮断面で表現

ストレート部材以外はメッシュ表現になるため、IFC上で断面がわかりにくい問題があります。
今後、多断面部材もIfcElementAssemblyにする案があります（検討中）。

#### 押し出し時のプロファイル選択

押し出し時は、断面形状の型に応じて次のIFCプロファイルを選びます。

| 断面形状 | IFCプロファイル |
| --- | --- |
| StbSecRoll-BOX | IfcRectangleHollowProfileDef |
| StbSecBuild-BOX （t1 == t2） | IfcRectangleHollowProfileDef |
| StbSecRoll-C  | IfcUShapeProfileDef |
| StbSecColumnCircle,StbSecPile_RC_ConventionalStraight,StbSecFigurePile_RC_Certified, StbSecRoundBar, CFT柱のコンクリート部 | IfcCircleProfileDef |
| StbSecRoll-H, StbSecBuild-H   | IfcIShapeProfileDef |
| StbSecPile_S_Straight, StbSecPipe | IfcCircleHollowProfileDef |
| StbSecColumnRect, StbSecBeamStraight,StbSecFoundation_RC_Rect,StbSecParapet_RC_TypeI, StbSecFlatBar, 鋼管CFT柱のコンクリート部 | IfcRectangleProfileDef |
| StbSecRoll-T, StbSecBuild-T | IfcTShapeProfileDef |
| StbSecLipC  | IfcCShapeProfileDef |


対応していない断面

- StbSecBuild-HAsymmetric
- StbSecRoll-2C
- StbSecRoll-2L
- StbSecLip2C
- StbSecParapet_RC_TypeL
- StbSecParapet_RC_TypeT
- StbSecPilePrecast_PHC 
- StbSecPilePrecast_ST 
- StbSecPilePrecast_SC 
- StbSecPilePrecast_PRC 
- StbSecPilePrecast_CPRC 
- StbSecPilePrecastNodular_PHC 
- StbSecPilePrecastNodular_PRC 
- StbSecPilePrecastNodular_CPRC 
- StbSecPilePrecastProduct
- StbSecSteelProduct

次の場合は、専用ProfileDefを使わず、任意形状(Arbitrary)を使います。
山形鋼はIFCにプロファイルがありますが、ST-Bridgeと配置基準の向きが異なるため、部材座標軸が反対になり、わかりにくくなるため、任意ポリラインで書き出しています。

- ShapeBuildBoxでt1 != t2
- StbSecRoll-L
- その他対応未掲載の断面形状

StbSecUndefined, StbSecSteelUndefinedおよび断面が不明な場合は10×10mmの仮定断面とし、IfcRectangleProfileDefで押し出します。

### 面材系部材（壁・スラブ）

- 板材は板厚方向への押し出し形状(SweptSolid)とします
- profileは任意形状(Arbitrary)を利用します
- 既定では開口形状はprofileに含めず、IfcOpeningElementとして出力します。
- 現状では開口の回転には対応していません

#### 板厚の設定

- StbSecSlab_RC_ConventionalStraight, StbSecWall_RC_Straightは通常の板厚を取得します
- テーパー形状は対応していないため、10mmの仮定板厚になります。
- StbSecSlabPrecast, StbSecProductSlabPrecastはST-Bridgeから板厚を取得できないため、10mmの仮定板厚になります。
- デッキスラブ（`StbSecSlabDeck`）は、`StbSecSlabDeckProduct`の`top_concrete`を板厚として使用します。デッキ高さを含む全厚ではなく、トップコンクリート厚さを用います。デッキスラブは同等品として複数の製品をもてるため、その場合は最初のものを使用し、その旨を情報メッセージとして出力します。実装で厚さを取得できなかった場合は警告を出し、10mmの仮定板厚で代替します。

## 多断面で断面切り替え位置が取得できなかった場合

ST-Bridgeで、断面の切り替え位置の数と断面数がうまく取得できずに整合しなかった場合、警告を出したうえで断面切り替え位置を部材長を等分割した位置に置き換えます。

## GlobalIdの設定方法

- ST-Bridge側の要素にguidがあれば、対応するIFCエンティティのGlobalIdに設定します
- guidがなければ新規guidを生成します
- IfcRelAggregatesやIfcRelContainedInSpatialStructureも新規guidとなります
- SRCとCFTはIfcElementAssemblyに要素のguidが振られるため、子要素のIfcColumn等は新規guidとなります。
- IFC変換は、ST-Bridgeを最新版に変換してからIFCへ変換します。
  v2.0.2からv2.1.0の変換の際に、1つの要素が複数の要素になる場合があり（StbOpen→StbOpenArrangementが該当）、この時2つ目以降の要素は新規のGUIDが付与されるため、IFC側から元の要素との対応がわからなくなる場合があります。

## 単位

出力するIFCファイルの長さ単位はmmです。

ST-Bridgeの単位はmmであり、IfcOpenShellへ値を渡す際は、
APIの要求に応じて内部的にmへ変換してから渡していますが、
ファイルの出力単位はmmとなります。

## その他注意事項
- 柱、間柱の基準点はST-Bridge仕様では「図心」となっていますが、現状では「断面の外形を包絡する長方形の中心」として出力しています。
長方形、円形など一般的な断面では問題になりませんが、T形鋼、溝形鋼、山形鋼などの図心位置がずれる断面については注意が必要です。
今後断面の図心計算を検討します。
- 折れ曲がりを表現する中間節点等については非対応です。
- 鉄骨のrの表現は対応していない場合があります。


## エラー時の扱い

- 変換中に問題が生じた場合は、内容に応じて警告やエラーを出力し、可能な限り変換を継続します
- 長さが0部材はエンティティの作成をスキップします
- 断面形状や板厚が不明の時は既定値で代替して警告出力します

Copyright 2026 TAISEI CORPORATION

# 『むぅ。のまち』3Dアート／世界設定基準

## 感情の核

この世界で最優先する感情は「大切にしたいほど可愛く、思わずむぎゅっとしたくなる衝動」である。写実そのものではなく、手で触れそうな材質、抱えられそうな量感、投げても安心して戻ってくる柔らかさを、現実の寸法と光の説得力で支える。すべての造形は、通常画角・接近画角・投げられた回転中の三つで評価する。

## 世界の約束

- 単位は1 Blender unit = 1 m。接地面をZ=0、個別アセットの原点を接地中心に置く。
- キャラクターは円・卵・雫を主形状にし、建築は角を残した丸い面取りで対比させる。
- 面取り幅は部材短辺の1–3%。玩具のような過大面取りと、CGらしい完全な鋭角を避ける。
- 生活の痕跡を各ヒーローアセットに最低三つ置く。傷だけでなく、注文票、忘れ物、使いかけの品など「誰が何をしたか」を説明できる痕跡にする。
- 色だけで地区を変えない。屋根、窓、入口、看板、舗装、植生、生活動線のうち最低四つを地区固有にする。

## 地区の建築文法

### こむぎ通り

ランドマークはパン屋。低い切妻屋根、蜂蜜色の木、クリーム色の漆喰、赤い日除けを使う。配達口→パン箱→自転車→坂道という朝の生活動線を作る。微小物語は注文票の残る配達自転車、焼きたてパン箱、青いリボンの郵便受け。

### 運河通り

ランドマークは橋と将来の魚市場。縦長窓、青緑の塗装、石の基壇、鉄柵、水際植生を使う。市場→橋→ベンチの動線を作る。微小物語は忘れられたマフラーとココアのベンチ、手紙の郵便受け、夕暮れ街灯。

### おまつり坂

ランドマークは鳥居と将来の神社。深い軒、木組み、石段、紙灯籠、季節飾りを使う。参道→屋台→休憩所の動線を作る。微小物語は祭りの配達自転車、準備中のパン箱、花籠を吊った街灯。

## 材質と照明

- Base ColorはsRGB。Normal／ORMはlinear。将来はキャラ1–2枚の2Kセット、建築は地区atlas、配信はKTX2を基本とする。
- 柔毛・布 roughness 0.78–0.96、木 0.55–0.82、塗装 0.35–0.62、経年金属 0.28–0.48、ゴム 0.78–0.9を目安にする。
- 金属、木、布、ガラスは色差だけに頼らず、粗さ、法線、縁摩耗、反射で読み分けられるようにする。
- ゲームはPMREM環境＋太陽光＋接地影＋ACESを基準とする。昼・夕・夜で露出を上げて誤魔化さず、材質差を保持する。
- ガラスのtransmission／IORはヒーロー部分だけに使い、遠景窓は発光shellまたは簡易表現にする。

## 命名と分割

- ルートに `asset`、`asset_id`、`display_name`、`units`、`story` を付ける。
- 動かす部位、材質が変わる部位、交換可能な部位だけを分離する。静的な細片は最終的に材質単位で統合する。
- 部品に `part` と `material_role` を付ける。ゲーム側の参照名は変更しない。
- キャラクターは目、口、眉、頬、耳、腕、脚、尾を変形可能にし、idle／walk／grab／throw／land／recoverを最終基準とする。

## 1アセットごとの合格工程

1. コンセプトと物語を一文で固定する。
2. 実寸blockoutを作り、8方向64pxのシルエットで識別できるか確認する。
3. high／low、UV、PBR、必要なrigまたはmorphを作る。
4. neutral turntableで正面・斜め・横・背面を検査する。
5. ゲームの通常・接近・遠景／回転中で検査する。
6. `renderer.info` と配信容量を記録し、基準内のときだけ次のアセットへ進む。

## 性能ゲート

- キャラLOD0: 45–70k triangles／30 draw calls以下。LOD1: 18–30k、LOD2: 6–12k。
- ヒーロー建築LOD0: 20–45k triangles／共有material 8以下。LOD1: 8–15k、LOD2: 1–4k。
- 小物: 2–12k triangles。通常画角で2px未満の細部は造形ではなく材質へ移す。
- mobileの同時表示: 150k triangles／100 draw calls以下。desktop: 350k／180以下。
- 初期critical payloadは5MB以下を目標にし、地区データは遅延ロード、反復物はInstancedMesh、GLBはMeshoptまたはDracoで圧縮する。

## 現在の制作順

1. コムギを全方向・ゲーム画角・性能まで通す。
2. 旗艦パン屋を一棟だけ完成させ、建築品質の基準にする。
3. パン箱、自転車、郵便受け、街灯、ベンチを地区の物語として統合する。
4. もちうし、もふじいを同じ変形・全方向基準へ更新する。
5. 運河の魚市場と橋、祭り坂の神社を別の建築文法で制作する。
6. LOD、材質統合、圧縮、実機性能を最終統合する。

## 制作時の一次資料

- [Blender Principled BSDF](https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html)
- [Blender glTF 2.0 exporter](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html)
- [Blender Shape Keys](https://docs.blender.org/manual/en/latest/animation/shape_keys/introduction.html)
- [Three.js GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html)
- [Three.js PMREMGenerator](https://threejs.org/docs/pages/PMREMGenerator.html)
- [Three.js InstancedMesh](https://threejs.org/docs/pages/InstancedMesh.html)
- [Three.js Color Management](https://threejs.org/manual/en/color-management.html)

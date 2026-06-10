# 貨物積み上げ可視化デモアプリ

## 使用言語

UI : html, js, THREE.js
Backend : python

## 全体の方針

UIは、packing_3d_astar_offline.htmlをベースとする。
Backendは、fastapiでAPIを公開する。

UIとBackendをそれぞれpodmanコンテナに配置。
podman-composeでコンテナの作成・起動・停止を管理する。

## ディレクトリ構成

```
root/
├── CLAUDE.md
├── podman-compose.yml          # 未作成
├── ui/
│   ├── packing_3d_astar_offline.html      # オリジナル（変更しない）
│   └── packing_3d_astar_offline_api.html  # API連携版（作成予定）
└── backend/
    ├── Dockerfile
    └── src/
        ├── main.py             # FastAPIエントリポイント（作成予定）
        └── requirements.txt    # 依存パッケージ（作成予定）
```

## UIの修正方針

packing_3d_astar_offline.htmlを元にpacking_3d_astar_offline_api.htmlを作成。
API呼び出しをして結果を受け取り、表示内容に反映する。

### UIが期待するデータ構造（PACKEDオブジェクト）

APIレスポンスのitemsは以下フォーマットのオブジェクト配列であること。

| フィールド | 型 | 説明 |
|---|---|---|
| id | number | アイテムID（1〜N） |
| kind | string | アイテム種別: `hard` / `soft` / `box` / `boston` |
| w | number | 幅（mm）X方向 |
| d | number | 奥行き（mm）Y方向 |
| h | number | 高さ（mm）Z方向 |
| x | number | 配置X座標（mm）コンテナ内原点から |
| y | number | 配置Y座標（mm）コンテナ内原点から |
| z | number | 配置Z座標（mm）コンテナ内原点から |
| cid | number | コンテナID（0〜4） |
| order | number | 積み付け順序（表示アニメーションに使用） |

### アイテム種別（kind）

| kind値 | 日本語名 | 表示色 |
|---|---|---|
| `hard` | ハードケース | `#e05555`（赤） |
| `soft` | ソフトケース | `#4a9fd4`（青） |
| `box` | 段ボール | `#5cb85c`（緑） |
| `boston` | ボストンバッグ | `#f0a030`（オレンジ） |

### コンテナ寸法

- 外形: 1920 × 1400 × 1490 mm（W × D × H）
- L字型の切り欠き: x=1495mm / z=510mm（右上角が除外）
  - 有効容積 = 1495 × 1400 × 1490 + 425 × 1400 × 980
- コンテナ数: 5基（ID: 0〜4）
- Three.jsスケール: 1/380（mm → Three.js単位）

### API連携版での変更点

- 画面上部に「CSVファイル選択」ボタンを追加
- ファイル選択後、`/predict`にPOSTしてレスポンスのPACKEDデータで描画を更新
- 送信中はローディング表示を行う
- エラー時はエラーメッセージをUIに表示する

## Backendの開発方針

内部のロジックは最適化の処理を実装予定だが、それは別途考える。
現時点ではUIからの呼び出しに固定値を返すようにすればよい。
固定値はオリジナルHTMLのPACKEDデータをそのまま流用する。

### Backend構成

- フレームワーク: FastAPI
- Python: 3.13
- 実行コマンド: `uvicorn main:app --host 0.0.0.0 --port 8000`
- CORS: UIコンテナ（ブラウザ）からのリクエストを許可する設定を入れる

### requirements.txt（最小構成）

```
fastapi
uvicorn[standard]
python-multipart
```

## APIの仕様

### GET /status

死活監視用。200を返す。

**レスポンス例:**
```json
{"status": "ok"}
```

### POST /predict

Backendの処理を実行する。

**リクエスト:**
- Content-Type: `multipart/form-data`
- フィールド: `file`（CSVファイル）
- CSVフォーマット（列順）: `id, kind, w, d, h`（ヘッダー行あり）

**CSVフォーマット例:**
```csv
id,kind,w,d,h
1,hard,600,400,300
2,soft,500,350,250
3,box,400,300,200
```

**レスポンス（JSON）:**
```json
{
  "items": [
    {
      "id": 1,
      "kind": "hard",
      "w": 600, "d": 400, "h": 300,
      "x": 0, "y": 0, "z": 0,
      "cid": 0,
      "order": 1
    }
  ]
}
```

## podman-compose設定

未作成。以下の構成で作成予定。

- UIコンテナ: Nginxでpacking_3d_astar_offline_api.htmlを配信（ポート: 8080）
- Backendコンテナ: FastAPI（ポート: 8000）
- ネットワーク: 同一podmanネットワーク内で相互通信

```yaml
# podman-compose.yml（作成予定）
version: "3"
services:
  ui:
    image: nginx:alpine
    ports:
      - "8080:80"
    volumes:
      - ./ui:/usr/share/nginx/html:ro
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    command: uvicorn main:app --host 0.0.0.0 --port 8000
    working_dir: /workspace/src
```

## 開発・動作確認手順

### UIのみ確認

`ui/packing_3d_astar_offline.html` をブラウザで直接開く（ビルド不要）。

### コンテナ一式の起動

```bash
podman-compose up --build
```

### コンテナの停止

```bash
podman-compose down
```

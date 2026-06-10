# 貨物積み上げ可視化デモ — 操作ガイド

最適化ロジックの担当者がデモを立ち上げ・確認するための手順書です。

---

## 実行環境の前提

以下がインストール済みであること。

| ソフトウェア | 確認コマンド |
|---|---|
| Podman | `podman --version` |
| podman-compose | `podman-compose --version` |

インターネット接続が必要です（初回ビルド時にDocker Hubからイメージを取得します）。

---

## ディレクトリ構成（概要）

```
root/
├── podman-compose.yml
├── ui/                        # フロントエンド（ブラウザ画面）
│   └── Dockerfile
├── backend/
│   └── src/
│       ├── main.py            # ← 最適化ロジックを実装するファイル
│       └── requirements.txt
└── sample.csv                 # 動作確認用サンプルCSV
```

---

## イメージのビルド

最初の起動時、またはコードを修正した後に実行します。

```bash
podman-compose build
```

---

## 起動

```bash
podman-compose up -d
```

`-d` はバックグラウンド起動のオプションです。コマンドがすぐに返ってきますが、裏でコンテナが動いています。

起動後、以下のURLにアクセスできます。

| URL | 内容 |
|---|---|
| http://localhost:8080 | デモ画面（UI） |
| http://localhost:8000/status | バックエンドの死活確認（`{"status":"ok"}` が返れば正常） |

---

## 起動状態の確認

```bash
podman-compose ps
```

`State` 列が `running` になっていれば正常です。

```
Name                  State     Ports
demo_ui_1             running   0.0.0.0:8080->80/tcp
demo_backend_1        running   0.0.0.0:8000->8000/tcp
```

---

## 停止

```bash
podman-compose down
```

---

## 最適化ロジックを実装・入れ替える手順

### 1. コードを修正する

`backend/src/main.py` の `predict` 関数内の以下の箇所を編集します。

```python
# TODO: ここに実際の最適化ロジックを実装する
# 現時点はオリジナルHTMLのPACKEDデータを固定値として返す
logger.info("固定値レスポンス返却: %d件", len(FIXED_ITEMS))
return {"items": FIXED_ITEMS}
```

実装後は、受け取った `rows`（CSVの各行）を処理して `items` 形式のリストを返すようにします。

`items` の各要素に必要なフィールドは以下の通りです。

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | number | アイテムID |
| `kind` | string | `hard` / `soft` / `box` / `boston` |
| `w` / `d` / `h` | number | 幅・奥行き・高さ（mm） |
| `x` / `y` / `z` | number | コンテナ内の配置座標（mm） |
| `cid` | number | コンテナID（0〜4） |
| `order` | number | 積み付け順序 |

追加のPythonライブラリが必要な場合は `backend/src/requirements.txt` に追記してください。

### 2. コンテナを再ビルドして再起動する

コードを修正したら、必ず以下のコマンドで反映させます。

```bash
podman-compose build backend
podman-compose up -d
```

> **ポイント:** `build` だけでは起動中のコンテナには反映されません。`up -d` まで実行して初めて新しいコードで動きます。

> **キャッシュについて:** `build` は変更のないレイヤー（`pip install` など）をキャッシュして高速化します。`main.py` の修正だけであれば通常の `build` で問題ありません。`requirements.txt` を変更したのにライブラリが更新されない、など動作がおかしい場合は `podman-compose build --no-cache backend` でキャッシュを無視して完全再ビルドしてください。

---

## ログの見方

バックエンドの処理状況はログで確認できます。

```bash
# バックエンドのログをリアルタイムで表示（Ctrl+C で終了）
podman-compose logs -f backend

# UIのログ（nginxのアクセスログ）
podman-compose logs -f ui

# 両方まとめて
podman-compose logs -f
```

**ログ出力例（CSVを送信したとき）:**

```
2026-04-16 12:00:01 [INFO] POST /predict - ファイル受信: sample.csv
2026-04-16 12:00:01 [INFO] ファイルサイズ: 342 bytes
2026-04-16 12:00:01 [INFO] CSVパース完了: 15件
2026-04-16 12:00:01 [INFO] 固定値レスポンス返却: 140件
```

---

## デモの操作手順

1. ブラウザで http://localhost:8080 を開く
2. 画面右上の **「CSVファイルを選択」** ボタンをクリック
3. `sample.csv`（または用意したCSVファイル）を選択
4. 自動でAPIが呼び出され、3D描画が更新される

---

## 注意事項

### コンテナ内のデータは保存されない

コンテナを停止・削除すると、コンテナ内で生じた変化（ログ、一時ファイルなど）はすべて消えます。ホスト側の `backend/src/` のファイルは消えません。

### コードを修正したら必ずリビルドする

コンテナはビルド時にソースコードを取り込む仕組みです。ホスト側のファイルを編集しても、`podman-compose build` を実行しない限り動いているコンテナには反映されません。

### ポートが競合する場合

別のアプリが8080番または8000番ポートを使用していると起動に失敗します。その場合は `podman-compose ps` や `podman ps` で競合プロセスを確認してください。

### APIのURLについて

UIの画面はブラウザから `http://localhost:8000` に直接アクセスします。バックエンドコンテナが起動していないとAPIエラーになります。

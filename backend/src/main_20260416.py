import csv
import io
import logging
import os

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Cargo Packing API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

RESULT_CSV_PATH = os.path.join(os.path.dirname(__file__), "placed_items_by_aster.csv")

def load_result_csv() -> list[dict]:
    """placed_items_by_aster.csv を読み込んでwork_order順にソートして返す"""
    if not os.path.exists(RESULT_CSV_PATH):
        raise FileNotFoundError(f"結果CSVが見つかりません: {RESULT_CSV_PATH}")

    with open(RESULT_CSV_PATH, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        raise ValueError("結果CSVにデータがありません")

    items = []
    for row in rows:
        items.append({
            "id":    int(row["id"]),
            "kind":  row["kind"].strip(),
            "w":     int(row["w"]),
            "d":     int(row["d"]),
            "h":     int(row["h"]),
            "x":     int(row["x"]),
            "y":     int(row["y"]),
            "z":     int(row["z"]),
            "cid":   int(row["container_id"]),
            "order": int(row["work_order"]),
        })

    # work_order昇順にソート
    items.sort(key=lambda p: p["order"])
    return items

VALID_KINDS = {"hard", "soft", "box", "boston"}

@app.get("/status")
def status():
    logger.info("GET /status")
    return {"status": "ok"}


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    logger.info("POST /predict - ファイル受信: %s", file.filename)

    if not file.filename.endswith(".csv"):
        logger.warning("拒否: CSVではないファイル: %s", file.filename)
        raise HTTPException(status_code=400, detail="CSVファイルを送信してください")

    content = await file.read()
    logger.info("ファイルサイズ: %d bytes", len(content))

    try:
        text = content.decode("utf-8-sig")  # BOM付きUTF-8にも対応
    except UnicodeDecodeError:
        logger.warning("拒否: エンコーディングエラー")
        raise HTTPException(status_code=400, detail="ファイルのエンコーディングはUTF-8にしてください")

    reader = csv.DictReader(io.StringIO(text))
    required_columns = {"id", "kind", "w", "d", "h"}
    if not required_columns.issubset(set(reader.fieldnames or [])):
        missing = required_columns - set(reader.fieldnames or [])
        logger.warning("拒否: 必要な列が不足: %s", missing)
        raise HTTPException(status_code=400, detail=f"CSVに必要な列がありません: {missing}")

    rows = list(reader)
    logger.info("CSVパース完了: %d件", len(rows))

    for row in rows:
        if row.get("kind") not in VALID_KINDS:
            logger.warning("拒否: kindの値が不正: '%s' (行: %s)", row.get("kind"), row)
            raise HTTPException(
                status_code=400,
                detail=f"kindの値が不正です: '{row.get('kind')}' (有効値: hard/soft/box/boston)"
            )

    # TODO: ここに実際の最適化ロジックを実装する
    # 現時点はオリジナルHTMLのPACKEDデータを固定値として返す

    # placed_items_by_aster.csv から最新の積み付け結果を読み込んで返す
    try:
        items = load_result_csv()
        logger.info("結果CSV読み込み完了: %d件", len(items))
        return {"items": items}
    except FileNotFoundError as e:
        logger.error("結果CSVが見つかりません: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error("結果CSV読み込みエラー: %s", e)
        raise HTTPException(status_code=500, detail=f"結果CSVの読み込みに失敗しました: {e}")

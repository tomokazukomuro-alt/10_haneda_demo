import csv
import io
import logging
import os
import random

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from solver import (
    Item,
    FreeBox,
    make_initial_node,
    solve_with_local_improve,
    create_container_boxes_l_shape,
)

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

VALID_KINDS = {"hard", "soft", "box", "boston"}

# コンテナ数
NUM_CONTAINERS = 5


def build_items_from_rows(rows: list[dict]) -> list[Item]:
    """CSVの行リストから Item リストを生成する"""
    items = []
    for row in rows:
        items.append(Item(
            id=str(row["id"]).strip(),
            w=int(row["w"]),
            d=int(row["d"]),
            h=int(row["h"]),
            kind=str(row["kind"]).strip(),
            weight=float(row.get("weight", 0.0)),
        ))
    return items


def run_solver(items: list[Item]) -> list[dict]:
    """
    ソルバーを実行し、積み付け結果をフロントエンド向けの dict リストで返す。

    戻り値の各要素:
        id, kind, w, d, h, x, y, z, cid, order
    """
    random.seed(0)

    # 初期自由直方体（L字型コンテナ×NUM_CONTAINERS）
    initial_free_boxes: list[FreeBox] = []
    for cid in range(NUM_CONTAINERS):
        initial_free_boxes.extend(create_container_boxes_l_shape(cid))

    root = make_initial_node(items, initial_free_boxes)

    # 初期解が1個求まった時点で返す（time_limit_secは事実上使われない）
    best = solve_with_local_improve(
        root,
        time_limit_sec=3600.0,   # 上限は長めに設定（初期解で即返るので実質不要）
        greedy_max_steps=100_000,
    )

    logger.info(
        "ソルバー完了: 置けた荷物=%d, 残り荷物=%d, g=%.0f",
        len(best.placed_items),
        len(best.remaining_items),
        best.g,
    )

    # work_order（現場積み込み順）の計算
    # ipynb と同じロジック: container_id → y/D + z/H → x の順にソート
    CONTAINER_D = 1400
    CONTAINER_H = 1490

    placed_work_order = sorted(
        best.placed_items,
        key=lambda p: (
            p.container_id,
            p.y / CONTAINER_D + p.z / CONTAINER_H,
            p.x,
        )
    )
    work_order_map = {p.id: i + 1 for i, p in enumerate(placed_work_order)}

    # フロントエンド向けに変換（work_order = order として返す）
    items_out = []
    for p in best.placed_items:
        items_out.append({
            "id":    int(p.id),
            "kind":  p.kind,
            "w":     p.w,
            "d":     p.d,
            "h":     p.h,
            "x":     p.x,
            "y":     p.y,
            "z":     p.z,
            "cid":   p.container_id,
            "order": work_order_map[p.id],
        })

    # work_order 昇順にソートして返す
    items_out.sort(key=lambda x: x["order"])
    return items_out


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
        if row.get("kind", "").strip() not in VALID_KINDS:
            logger.warning("拒否: kindの値が不正: '%s'", row.get("kind"))
            raise HTTPException(
                status_code=400,
                detail=f"kindの値が不正です: '{row.get('kind')}' (有効値: hard/soft/box/boston)"
            )

    try:
        items = build_items_from_rows(rows)
        logger.info("Itemリスト生成完了: %d件", len(items))

        result = run_solver(items)
        logger.info("積み付け結果: %d件", len(result))

        return {"items": result}

    except Exception as e:
        logger.error("ソルバーエラー: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"積み付け計算に失敗しました: {e}")

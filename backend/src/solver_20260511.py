from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple, Optional
from collections import defaultdict
import time
import random


# =========================
# データ構造
# =========================

@dataclass
class Item:
    """荷物1つ分の情報"""
    id: str
    w: int
    d: int
    h: int
    kind: str  # 'hard', 'soft', 'box', 'boston'
    weight: float  # ★ 追加：重さ


@dataclass
class PlacedItem:
    """積み付け結果"""
    id: str
    kind: str
    w: int
    d: int
    h: int
    x: int
    y: int
    z: int
    container_id: int


@dataclass
class OccupiedBox:
    """実際に荷物を置いたときの占有領域"""
    x: int
    y: int
    z: int
    w: int
    d: int
    h: int


@dataclass
class FreeBox:
    """自由直方体 (コンテナ内の空き領域)"""
    container_id: int
    W: int
    D: int
    H: int
    x: int
    y: int
    z: int
    box_layers: int = 0      # 下にある段ボールの段数
    boston_layers: int = 0   # 下にあるボストンの段数


@dataclass
class SearchNode:
    """
    探索木のノード
    """
    placed_items: List[PlacedItem]
    free_boxes: List[FreeBox]
    remaining_items: List[Item]
    g: float
    h: float
    parent: Optional["SearchNode"] = None

    @property
    def f(self) -> float:
        return self.g + self.h


# =========================
# 姿勢生成
# =========================

def generate_orientations(item: Item) -> List[Tuple[int, int, int]]:
    sizes = (item.w, item.d, item.h)
    # 高さ方向固定（hは常に高さ）
    w, d, h = sizes
    orientations = [
        (w, d, h),
        (d, w, h),
    ]
    return orientations

# def generate_orientations(item: Item) -> List[Tuple[int, int, int]]:
#     """
#     荷物の向き（w,d,h）を 6 方向すべて返す（高さ方向の回転も許可）
#     重複寸法がある場合（例: w==d など）は重複を除去する。
#     """
#     from itertools import permutations

#     dims = (item.w, item.d, item.h)
#     # 3次元の順列は最大6通り
#     uniq = list(dict.fromkeys(permutations(dims, 3)))  # 順序保持でユニーク化
#     return [tuple(map(int, p)) for p in uniq]

# def generate_orientations(item: Item) -> List[Tuple[int, int, int]]:
#     """
#     高さ方向(h)が最小となる向きだけを返す。
#     その最小高さを固定した上で、底面(w,d)の入れ替え2方向のみ。
#     重複寸法がある場合は重複を除去する。
#     """
#     w0, d0, h0 = item.w, item.d, item.h

#     # 高さ候補として使える寸法
#     dims = [w0, d0, h0]
#     min_h = min(dims)

#     # 高さに min_h を採用したときの「残り2辺」を底面にする
#     # min_h が複数箇所にある場合も考慮して全パターン作ってユニーク化
#     candidates = []

#     for idx, val in enumerate((w0, d0, h0)):
#         if val != min_h:
#             continue
#         # idx を高さにしたときの残り2辺
#         others = [w0, d0, h0]
#         others.pop(idx)
#         a, b = others[0], others[1]

#         candidates.append((a, b, min_h))
#         candidates.append((b, a, min_h))

#     # 重複除去（順序保持）
#     uniq = list(dict.fromkeys(candidates))
#     return uniq


# =========================
# 段積み制約チェック
# =========================

def stacking_allowed(
    fb: FreeBox,
    item: Item,
    max_box_layers: int = 2,
    max_boston_layers: int = 2
) -> bool:
    if item.kind == "box":
        return fb.box_layers < max_box_layers
    if item.kind == "boston":
        return fb.boston_layers < max_boston_layers
    return True


# =========================
# 自由直方体更新系
# =========================

def subtract_box_general(fb: FreeBox, ob: OccupiedBox) -> List[FreeBox]:
    FX0, FY0, FZ0 = fb.x, fb.y, fb.z
    FX1, FY1, FZ1 = fb.x + fb.W, fb.y + fb.D, fb.z + fb.H

    BX0, BY0, BZ0 = ob.x, ob.y, ob.z
    BX1, BY1, BZ1 = ob.x + ob.w, ob.y + ob.d, ob.z + ob.h

    ix0, iy0, iz0 = max(FX0, BX0), max(FY0, BY0), max(FZ0, BZ0)
    ix1, iy1, iz1 = min(FX1, BX1), min(FY1, BY1), min(FZ1, BZ1)

    if ix0 >= ix1 or iy0 >= iy1 or iz0 >= iz1:
        return [fb]

    res: List[FreeBox] = []

    if ix0 > FX0: # 自由直方体の左側部分が残る場合
        res.append(
            FreeBox(
                container_id=fb.container_id,
                W=ix0 - FX0,
                D=fb.D,
                H=fb.H,
                x=FX0,
                y=FY0,
                z=FZ0,
                box_layers=fb.box_layers,
                boston_layers=fb.boston_layers,
            )
        )

    if ix1 < FX1: # 自由直方体の右側部分が残る場合
        res.append(
            FreeBox(
                container_id=fb.container_id,
                W=FX1 - ix1,
                D=fb.D,
                H=fb.H,
                x=ix1,
                y=FY0,
                z=FZ0,
                box_layers=fb.box_layers,
                boston_layers=fb.boston_layers,
            )
        )

    if iy0 > FY0: # 自由直方体の前側部分が残る場合
        res.append(
            FreeBox(
                container_id=fb.container_id,
                W=fb.W,
                D=iy0 - FY0,
                H=fb.H,
                x=FX0,
                y=FY0,
                z=FZ0,
                box_layers=fb.box_layers,
                boston_layers=fb.boston_layers,
            )
        )

    if iy1 < FY1: # 自由直方体の後側部分が残る場合
        res.append(
            FreeBox(
                container_id=fb.container_id,
                W=fb.W,
                D=FY1 - iy1,
                H=fb.H,
                x=FX0,
                y=iy1,
                z=FZ0,
                box_layers=fb.box_layers,
                boston_layers=fb.boston_layers,
            )
        )

    if iz0 > FZ0: # 自由直方体の下側部分が残る場合
        res.append(
            FreeBox(
                container_id=fb.container_id,
                W=fb.W,
                D=fb.D,
                H=iz0 - FZ0,
                x=FX0,
                y=FY0,
                z=FZ0,
                box_layers=fb.box_layers,
                boston_layers=fb.boston_layers,
            )
        )

    if iz1 < FZ1: # 自由直方体の上側部分が残る場合
        res.append(
            FreeBox(
                container_id=fb.container_id,
                W=fb.W,
                D=fb.D,
                H=FZ1 - iz1,
                x=FX0,
                y=FY0,
                z=iz1,
                box_layers=fb.box_layers,
                boston_layers=fb.boston_layers,
            )
        )

    return res


def subtract_box_host(fb: FreeBox, ob: OccupiedBox, item: Item) -> List[FreeBox]:
    parts = subtract_box_general(fb, ob) # 自由直方体分割（一般版）
    new_parts: List[FreeBox] = []

    for b in parts:
        box_layers = b.box_layers
        boston_layers = b.boston_layers

        if (
            b.z >= ob.z + ob.h and
            b.x < ob.x + ob.w and b.x + b.W > ob.x and
            b.y < ob.y + ob.d and b.y + b.D > ob.y
        ):
            if item.kind == "box":
                box_layers += 1
            elif item.kind == "boston":
                boston_layers += 1

        new_parts.append(
            FreeBox(
                container_id=b.container_id,
                W=b.W,
                D=b.D,
                H=b.H,
                x=b.x,
                y=b.y,
                z=b.z,
                box_layers=box_layers,
                boston_layers=boston_layers,
            )
        )

    return new_parts


# =========================
# 自由直方体の整理
# =========================

def is_contained(inner: FreeBox, outer: FreeBox) -> bool:
    if inner.container_id != outer.container_id:
        return False

    ix0, iy0, iz0 = inner.x, inner.y, inner.z
    ix1, iy1, iz1 = inner.x + inner.W, inner.y + inner.D, inner.z + inner.H

    ox0, oy0, oz0 = outer.x, outer.y, outer.z
    ox1, oy1, oz1 = outer.x + outer.W, outer.y + outer.D, outer.z + outer.H

    return (
        ix0 >= ox0 and iy0 >= oy0 and iz0 >= oz0 and
        ix1 <= ox1 and iy1 <= oy1 and iz1 <= oz1
    )


def remove_contained_free_boxes(free_boxes: List[FreeBox]) -> List[FreeBox]:
    n = len(free_boxes)
    if n <= 1:
        return free_boxes

    # 体積の大きい順にソート（大きい方が outer になりやすい）
    boxes = sorted(
        free_boxes,
        key=lambda fb: fb.W * fb.D * fb.H,
        reverse=True,
    )

    result: List[FreeBox] = []

    for i, fb in enumerate(boxes):
        contained = False
        # 自分より「大きい or 同じ体積」のものだけチェックすればよい
        for j in range(i):  # 0..i-1 は fb より体積が大きい/同じ
            if is_contained(fb, boxes[j]):
                contained = True
                break
        if not contained:
            result.append(fb)

    return result


def split_all_free_boxes(
    free_boxes: List[FreeBox],
    host_fb: FreeBox,
    ob: OccupiedBox,
    item: Item,
) -> List[FreeBox]:
    new_list: List[FreeBox] = []

    for fb in free_boxes:
        if fb.container_id == host_fb.container_id:
            if fb is host_fb:
                new_list.extend(subtract_box_host(fb, ob, item))
            else:
                new_list.extend(subtract_box_general(fb, ob))
        else:
            new_list.append(fb)

    new_list = remove_contained_free_boxes(new_list)

    return new_list


# =========================
# コストとヒューリスティック
# =========================

def compute_g_value(placed: List[PlacedItem]) -> float:
    max_height_by_container = {}

    for p in placed:
        z_top = p.z + p.h
        cid = p.container_id
        if cid not in max_height_by_container:
            max_height_by_container[cid] = z_top
        else:
            if z_top > max_height_by_container[cid]:
                max_height_by_container[cid] = z_top

    return float(sum(max_height_by_container.values()))


def compute_h_value(
    remaining_items: List[Item],
    placed_items: List[PlacedItem],
    free_boxes: List[FreeBox],
) -> float:
    """
    ヒューリスティクス値 h の定義:
      1. 未投入荷物のうち体積最大の荷物 (max_item) を求める
      2. max_item の体積以上の自由直方体だけに free_boxes を絞る
      3. 各コンテナごとに、絞った自由直方体の z の最小値 z_min を求める
      4. z_min + max_item.h を計算
      5. そのコンテナの現時点の荷物の天井位置 top_z と比較し、
           diff = max( (z_min + max_item.h) - top_z, 0 )
         を求める
      6. すべてのコンテナの diff の中で最小値を h とする
    """

    # 未投入荷物がないなら 0
    if not remaining_items:
        return 0.0

    # 1. 未投入荷物の中で体積最大のもの
    max_item = max(
        remaining_items,
        key=lambda it: it.w * it.d
    )
    max_area = max_item.w * max_item.d

    # 2. max_area 以上の容量を持つ自由直方体だけに絞る
    candidate_free_boxes = [
        fb for fb in free_boxes
        if fb.W * fb.D >= max_area
    ]
    if not candidate_free_boxes:
        # どこにも入る余地がないと判断して 0 とする
        return 0.0

    # 各コンテナの現時点の天井位置 top_z を計算
    max_height_by_container = {}
    for p in placed_items:
        z_top = p.z + p.h
        cid = p.container_id
        if cid not in max_height_by_container or z_top > max_height_by_container[cid]:
            max_height_by_container[cid] = z_top

    # 3〜6. コンテナごとに diff を計算し、その最小値を h にする
    from collections import defaultdict
    fb_by_container = defaultdict(list)
    for fb in candidate_free_boxes:
        fb_by_container[fb.container_id].append(fb)

    min_diff = None

    for cid, fb_list in fb_by_container.items():
        # 3. 絞った自由直方体の z の最小値
        z_min = min(fb.z for fb in fb_list)

        # そのコンテナの現時点の天井位置（荷物がなければ 0）
        top_z = max_height_by_container.get(cid, 0.0)

        # 4,5. z_min + max_item.h と top_z の差
        value = z_min + max_item.h
        diff = max(value - top_z, 0.0)  # 0 以上

        if min_diff is None or diff < min_diff:
            min_diff = diff

    if min_diff is None:
        return 0.0

    return float(min_diff)


# =========================
# 自由直方体の最大値（体積）の算出
# =========================

def max_free_box_volume(free_boxes: List[FreeBox]) -> int:
    """
    自由直方体リストから、
      - コンテナごとに W*D*H の体積が最大の値を求め、
      - それらをコンテナ間で総和した値
    を返す。

    例:
      container 0: [100, 200] -> 最大 200
      container 1: [150]      -> 最大 150
      => 返り値は 200 + 150 = 350
    """
    if not free_boxes:
        return 0

    max_vol_by_container = defaultdict(int)

    for fb in free_boxes:
        vol = fb.W * fb.D * fb.H
        cid = fb.container_id
        if vol > max_vol_by_container[cid]:
            max_vol_by_container[cid] = vol

    return sum(max_vol_by_container.values())


def state_max_free_box_volume(node: SearchNode) -> int:
    """
    ある状態（SearchNode）において、
    「コンテナごとの最大自由直方体体積の総和」を返す。
    """
    return max_free_box_volume(node.free_boxes)


# =========================
# 初期状態
# =========================

def make_initial_node(
    items: List[Item],
    initial_free_boxes: List[FreeBox],
) -> SearchNode:
    placed: List[PlacedItem] = []
    remaining: List[Item] = list(items)
    free_boxes = list(initial_free_boxes)

    g = compute_g_value(placed)
    # h = compute_h_value(remaining, placed, free_boxes)  # ← 計算しない
    h = 0.0

    return SearchNode(
        placed_items=placed,
        free_boxes=free_boxes,
        remaining_items=remaining,
        g=g,
        h=h,
        parent=None,
    )


# =========================
# パッキングのメインロジック（FB選択）
# =========================

# def select_position_for_item(
#     item: Item,
#     free_boxes: List[FreeBox],
#     TOP_K: int = 1  # z 最小候補の中から gap 小さい順に何個残すか
# ) -> List[Tuple[FreeBox, Tuple[int, int, int]]]:
#     """
#     ある荷物 item を置くのに適した (FreeBox, 姿勢) の候補を
#     すべて返す関数。

#     ロジック:
#       1. stacking_allowed を満たす free_boxes × orientations から、
#          置けるものを列挙
#       2. z が最小のものだけに絞る
#       3. その中を gap (= min(W-w, D-d)) の小さい順にソート
#       4. 先頭 TOP_K 個を返す

#     戻り値:
#       List[(fb, (w, d, h))]  （候補が無い場合は空リスト）
#     """

#     orientations = generate_orientations(item)

#     candidates: List[Tuple[int, FreeBox, Tuple[int, int, int]]] = []
#     min_z: Optional[int] = None

#     for fb in free_boxes:
#         if not stacking_allowed(fb, item):
#             continue

#         for (w, d, h) in orientations:
#             if w <= fb.W and d <= fb.D and h <= fb.H:
#                 z = fb.z
#                 gap = min(fb.W - w, fb.D - d)

#                 if min_z is None or z < min_z:
#                     # より z が小さい候補が見つかったのでリセット
#                     min_z = z
#                     candidates = [(gap, fb, (w, d, h))]
#                 elif z == min_z:
#                     # 同じ z なら候補に追加
#                     candidates.append((gap, fb, (w, d, h)))

#     if not candidates:
#         return []

#     # gap 昇順でソートし、TOP_K 個に絞る
#     candidates.sort(key=lambda x: x[0])
#     candidates = candidates[:TOP_K]

#     # (gap, fb, orient) -> (fb, orient) の形で返す
#     return [(fb, orient) for (gap, fb, orient) in candidates]

# def select_position_for_item(
#     node: SearchNode,               # ★ 追加：現在ノードを受け取る
#     item: Item,
#     free_boxes: List[FreeBox],
#     TOP_K: int = 1
# ) -> List[Tuple[FreeBox, Tuple[int, int, int], Tuple[int, int, int]]]:
#     """
#     ある荷物 item を置くのに適した (FreeBox, 姿勢, 位置) の候補を返す。

#     優先順位:
#       1) 配置後の g 値が最小
#       2) z が最小
#       3) gap (= min(W-w, D-d)) が最小
#       4) 先頭 TOP_K 個
#     """
#     orientations = generate_orientations(item)

#     # 現在までの置き済みから、コンテナごとの天井位置を前計算（gの増分計算用）
#     current_top = defaultdict(int)
#     for p in node.placed_items:
#         current_top[p.container_id] = max(current_top[p.container_id], p.z + p.h)

#     # 候補: (g_after, z, gap, fb, orient, pos)
#     candidates: List[Tuple[float, int, int, FreeBox, Tuple[int, int, int], Tuple[int, int, int]]] = []

#     for fb in free_boxes:
#         if not stacking_allowed(fb, item):
#             continue

#         for (w, d, h) in orientations:
#             if w <= fb.W and d <= fb.D and h <= fb.H:
#                 z = fb.z
#                 gap = min(fb.W - w, fb.D - d)

#                 # 左右2候補（同一なら1つ）
#                 pos_left = (fb.x, fb.y, fb.z)
#                 pos_right = (fb.x + fb.W - w, fb.y, fb.z)
#                 positions = [pos_left] if pos_left == pos_right else [pos_right, pos_left]

#                 for pos in positions:
#                     px, py, pz = pos
#                     # この配置をした場合のそのコンテナの新しい天井
#                     new_top_c = max(current_top[fb.container_id], pz + h)

#                     # g = 各コンテナの天井の総和
#                     # ここでは「対象コンテナ以外は不変」なので増分で計算できる
#                     # total_current_g は毎回計算せず、sum(current_top.values()) から差し替え
#                     # ただし current_top に存在しないコンテナもあるので defaultdict(int) を使う
#                     total_current_g = float(sum(current_top.values()))
#                     g_after = total_current_g - float(current_top[fb.container_id]) + float(new_top_c)

#                     candidates.append((g_after, z, gap, fb, (w, d, h), pos))

#     if not candidates:
#         return []

#     # 2) z最小で絞る（従来条件）
#     min_z = min(c[1] for c in candidates)
#     candidates = [c for c in candidates if c[1] == min_z]

#     # 1) g最小で絞る
#     min_g = min(c[0] for c in candidates)
#     candidates = [c for c in candidates if c[0] == min_g]

#     # 3) gap昇順で並べて TOP_K
#     candidates.sort(key=lambda x: x[2])
#     candidates = candidates[:TOP_K]

#     return [(fb, orient, pos) for (_, _, _, fb, orient, pos) in candidates]

def select_position_for_item(
    item: Item,
    free_boxes: List[FreeBox],
    TOP_K: int = 1  # z 最小候補の中から gap 小さい順に何個残すか
) -> List[Tuple[FreeBox, Tuple[int, int, int]]]:
    """
    ある荷物 item を置くのに適した (FreeBox, 姿勢) の候補を
    すべて返す関数。

    ロジック:
      1. stacking_allowed を満たす free_boxes × orientations から、
         置けるものを列挙
      2. z が最小のものだけに絞る
      3. その中を gap (= min(W-w, D-d)) の小さい順にソート
      4. 先頭 TOP_K 個を返す

    戻り値:
      List[(fb, (w, d, h))]  （候補が無い場合は空リスト）
    """

    orientations = generate_orientations(item)

    candidates: List[Tuple[int, FreeBox, Tuple[int, int, int]]] = []
    min_z: Optional[int] = None

    for fb in free_boxes:
        if not stacking_allowed(fb, item):
            continue

        for (w, d, h) in orientations:
            if w <= fb.W and d <= fb.D and h <= fb.H:
                z = fb.z
                gap = min(fb.W - w, fb.D - d)

                if min_z is None or z < min_z:
                    # より z が小さい候補が見つかったのでリセット
                    min_z = z
                    candidates = [(gap, fb, (w, d, h))]
                elif z == min_z:
                    # 同じ z なら候補に追加
                    candidates.append((gap, fb, (w, d, h)))

    if not candidates:
        return []

    # gap 昇順でソートし、TOP_K 個に絞る
    candidates.sort(key=lambda x: x[0])
    candidates = candidates[:TOP_K]

    # (gap, fb, orient) -> (fb, orient) の形で返す
    return [(fb, orient) for (gap, fb, orient) in candidates]


# =========================
# ノード展開（位置指定付き）
# =========================

def place_item_and_create_child(
    parent: SearchNode,
    item: Item,
    fb: FreeBox,
    orient: Tuple[int, int, int],
    position: Tuple[int, int, int],
) -> SearchNode:
    """
    親ノード parent から、item を fb 内の position に orient で配置した SearchNode を作る。
    """
    w, d, h = orient
    px, py, pz = position

    new_placed = parent.placed_items.copy()
    new_placed.append(
        PlacedItem(
            id=item.id,
            kind=item.kind,
            w=w, d=d, h=h,
            x=px, y=py, z=pz,
            container_id=fb.container_id,
        )
    )

    ob = OccupiedBox(x=px, y=py, z=pz, w=w, d=d, h=h)
    new_free_boxes = split_all_free_boxes(
        parent.free_boxes,
        host_fb=fb,
        ob=ob,
        item=item,
    )

    # ★ list 内包表記より copy() + remove() の方が少しだけ軽め
    new_remaining = parent.remaining_items.copy()
    new_remaining.remove(item)

    g = compute_g_value(new_placed)
    # h_val = compute_h_value(new_remaining, new_placed, new_free_boxes)
    h_val = 0.0

    return SearchNode(
        placed_items=new_placed,
        free_boxes=new_free_boxes,
        remaining_items=new_remaining,
        g=g,
        h=h_val,
        parent=parent,
    )


def expand_node(node: SearchNode) -> List[SearchNode]:
    children: List[SearchNode] = []

    kind_order = ["hard", "soft", "box", "boston"]

    for kind in kind_order:
        same_kind_items = [it for it in node.remaining_items if it.kind == kind]

        if kind == "hard":
            same_kind_items.sort(key=lambda it: it.w * it.d * it.h, reverse=True)
        else:
            same_kind_items.sort(key=lambda it: it.weight, reverse=True)

        for item in same_kind_items:
            # ★ node を渡す / 戻りが (fb, orient, pos)
            # candidates = select_position_for_item(node, item, node.free_boxes)
            candidates = select_position_for_item(item, node.free_boxes)

            if not candidates:
                continue

            # for fb, orient, pos in candidates:
            for fb, orient in candidates:
                w, d, h = orient

                # 候補1: 左端
                pos_left = (fb.x, fb.y, fb.z)

                # 候補2: 右端（fb.W の右端から w 分戻った位置）
                pos_right = (fb.x + fb.W - w, fb.y, fb.z)

                # 左・右両方（同じなら1つだけ）
                if pos_left == pos_right:
                    positions = [pos_left]
                else:
                    # 右優先だが、ここでは両方作る
                    positions = [pos_right, pos_left]

                for pos in positions:
                    child = place_item_and_create_child(node, item, fb, orient, pos)
                    children.append(child)

            return children

    return []


# ========================
# 貪欲ロールアウト＆局所探索
# ========================

def greedy_complete_from_node(
    start_node: SearchNode,
    max_steps: int = 100_000,
    time_limit_sec: Optional[float] = None,
) -> SearchNode:
    """
    ある部分状態 start_node から、
    分岐なしで expand_node を繰り返し、
    各ステップで children のうち
      state_max_free_box_volume(child)
    が最大の子ノードを 1 つだけ選んで進める。

    ・全部入り完全解に到達できればそのノードを返す
    ・これ以上置けなくなった／max_steps を超えたら、その時点のノードを返す
    ・time_limit_sec が指定されていれば、その時間を超えたら打ち切る
    """
    node = start_node
    steps = 0

    start_time = time.time() if time_limit_sec is not None else None

    while node.remaining_items and steps < max_steps:
        # 時間制限チェック
        if time_limit_sec is not None and start_time is not None:
            if time.time() - start_time >= time_limit_sec:
                break

        children = expand_node(node)
        if not children:
            # これ以上置けない
            break

        # ★ 各 child について state_max_free_box_volume を計算し、
        #    その値が最大の child を 1 つだけ採用
        # best_child = max(children, key=state_max_free_box_volume)
        # node = best_child
        # ランダムに選ぶバージョン
        node = random.choice(children)

        steps += 1

    return node


def reconstruct_path(node: SearchNode) -> List[SearchNode]:
    """
    root から node までの SearchNode のリストを返す。
    [root, ..., node]
    """
    path = []
    cur = node
    while cur is not None:
        path.append(cur)
        cur = cur.parent
    path.reverse()
    return path


def local_improve_by_branch_and_greedy(
    best_node: SearchNode,
    greedy_max_steps: int = 100_000,
    global_deadline: Optional[float] = None,  # ★ 追加：この時刻を超えたらやめる
) -> SearchNode:
    """
    best_node（通常は全荷物入りの最良解）から、
    経路上のいくつかのノードを分岐ポイントに選び、
    そこから別の子ノードへ分岐して greedy_complete_from_node を実行することで
    さらに良い解が得られないか探る。

    ・global_deadline: solve_with_local_improve から渡される「全体締切時刻」
    """
    path = reconstruct_path(best_node)

    # root と leaf は除いて、途中のノードだけを分岐ポイント候補にする
    if len(path) <= 2:
        return best_node

    # 途中ノード (path[1:-1]) 
    branch_points = path[1:-1]
    # ランダムに並び替え
    random.shuffle(branch_points)

    current_best = best_node

    for bp in branch_points:
        # ★ グローバル締切チェック
        if global_deadline is not None and time.time() >= global_deadline:
            break

        children = expand_node(bp)
        if not children:
            continue

        # 分岐元の荷物数と、候補の子ノード数を表示
        print(f"[LocalImprove] 分岐元の置けた荷物数={len(bp.placed_items)}, 子ノード数={len(children)}")

        for child in children:

            # ★ 子ごとにも締切チェック
            if global_deadline is not None and time.time() >= global_deadline:
                break

            # 残り時間を greedy に渡す
            remaining_time_for_greedy: Optional[float] = None
            if global_deadline is not None:
                remaining_time_for_greedy = global_deadline - time.time()
                if remaining_time_for_greedy <= 0:
                    break

            rollout = greedy_complete_from_node(
                child,
                max_steps=greedy_max_steps,
                time_limit_sec=remaining_time_for_greedy,  # ★ ここがポイント
            )

            # 完全解になっていて、かつ g が良ければ更新
            if not rollout.remaining_items and rollout.g < current_best.g:
                current_best = rollout
                print(
                    f"[LocalImprove] 改良解を発見: g={current_best.g:.0f}, "
                    f"分岐元の置けた荷物数={len(bp.placed_items)}, "
                    f"新しい解の置けた荷物数={len(current_best.placed_items)}"
                )
                return current_best

    return current_best


GLOBAL_COUNTER = 0

def solve_with_local_improve(
    initial_node: SearchNode,
    time_limit_sec: float = 120.0,
    greedy_max_steps: int = 100_000,
) -> SearchNode:
    """
    A* は使わず、
      1. 貪欲法で初期解を1つ作る
      2. その解に対して local_improve_by_branch_and_greedy を
         時間制限いっぱいまで繰り返し適用して局所探索する
    だけを行うソルバ。

    さらに、
      - 「改善解が 60 秒以上更新されなかったら停止」
      - 「関数呼び出し全体で time_limit_sec 秒以内」
    を両方満たすようにする。
    """
    global GLOBAL_COUNTER
    GLOBAL_COUNTER += 1
    print(f"[Solver] solve_with_local_improve called #{GLOBAL_COUNTER}")
    print(f"[Solver] solve_with_local_improve CALLED at {time.time()}")
    start_time = time.time()
    deadline = start_time + time_limit_sec           # ★ 全体締切
    NO_IMPROVE_LIMIT_SEC = 120.0                      # ← 改良解が更新されない最大時間（秒）

    # -----------------------------
    # 1. 貪欲法で初期解を作る
    #    ※ ここも deadline を見る
    # -----------------------------
    remaining_for_greedy = max(deadline - time.time(), 0.0)
    current_best = greedy_complete_from_node(
        initial_node,
        max_steps=greedy_max_steps,
        time_limit_sec=remaining_for_greedy,         # ★ ここで時間制限
    )
    print(
        f"[Solver] 初期貪欲解: "
        f"置けた荷物数={len(current_best.placed_items)}, "
        f"g={current_best.g:.0f}, "
        f"残り荷物={len(current_best.remaining_items)}"
    )

    # モードに応じて動作を切り替え
    # fast: 初期解1個で即返す
    # precise: 時間制限いっぱい(time_limit_sec)まで局所探索を続ける
    if getattr(solve_with_local_improve, '_mode', 'fast') == 'fast':
        # 初期解が1個求まった時点で即返す（局所探索は行わない）
        print(
            f"[Solver] 初期解を返します: "
            f"残り荷物={len(current_best.remaining_items)}, "
            f"g={current_best.g:.0f}"
        )
        return current_best

    iterations = 0
    last_improvement_time = time.time()  # 初期解を「最新の改良」とみなす

    # -----------------------------
    # 2. local_improve を時間制限まで回す
    #    + NO_IMPROVE_LIMIT_SEC 秒間改善しなければ終了
    # -----------------------------
    while True:
        now = time.time()
        elapsed = now - start_time
        no_improve_elapsed = now - last_improvement_time

        if elapsed >= time_limit_sec or now >= deadline:
            print(
                f"[Solver] 局所探索の時間制限 {time_limit_sec} 秒に達したので終了 "
                f"(反復回数={iterations})"
            )
            break

        if no_improve_elapsed >= NO_IMPROVE_LIMIT_SEC:
            print(
                f"[Solver] {NO_IMPROVE_LIMIT_SEC} 秒以上改善が無かったため終了 "
                f"(反復回数={iterations})"
            )
            break

        iterations += 1

        candidate = local_improve_by_branch_and_greedy(
            current_best,
            greedy_max_steps=greedy_max_steps,
            global_deadline=deadline,
        )

        better = False
        if len(candidate.remaining_items) < len(current_best.remaining_items):
            better = True
        elif (
            len(candidate.remaining_items) == len(current_best.remaining_items)
            and candidate.g < current_best.g
        ):
            better = True

        if better:
            print(
                f"[Solver] 改善: iter={iterations}, "
                f"残り荷物 {len(current_best.remaining_items)} → {len(candidate.remaining_items)}, "
                f"g {current_best.g:.0f} → {candidate.g:.0f}"
            )
            current_best = candidate
            last_improvement_time = time.time()
            continue

    print(
        f"[Solver] 探索終了: 反復回数={iterations}, "
        f"残り荷物={len(current_best.remaining_items)}, "
        f"g={current_best.g:.0f}"
    )
    return current_best


# =========================
# 初期自由直方体
# =========================

def create_container_boxes_l_shape(container_id: int) -> List[FreeBox]:
    return [
        FreeBox(
            container_id=container_id,
            W=1495, D=1400, H=1490,
            x=0, y=0, z=0,
        ),
        FreeBox(
            container_id=container_id,
            W=1920, D=1400, H=980,
            x=0, y=0, z=510,
        )
    ]


# =========================
# Excel 読み込み
# =========================

def load_items_from_excel(path: str) -> List[Item]:
    import pandas as pd

    df = pd.read_excel(path, skiprows=10)
    df['KIND'] = df['形状']
    df.loc[df['KIND'] == 'キャリーケース', 'KIND'] = df.loc[df['KIND'] == 'キャリーケース', '材質']
    df = df.iloc[:]

    kind_map = {
        "ハードケース": "hard",
        "ソフトケース": "soft",
        "段ボール": "box",
        "ボストンバッグ": "boston",
    }

    items: List[Item] = []
    for _, row in df.iterrows():
        kind = kind_map.get(str(row["KIND"]), "box")
        items.append(
            Item(
                id=str(row["No."]),
                w=int(row["L"]),
                d=int(row["W"]),
                h=int(row["H"]),
                kind=kind,
                weight=float(row["重量（kg）"]),  # ★ ここで重さをセット
            )
        )
    return items


# =========================
# 可視化
# =========================

def compute_usable_volume_for_container(fb_list: List[FreeBox]) -> int:
    """
    1つのコンテナ内の FreeBox 群が与えられたとき、
    それらの「和集合」の体積（重なりを除いた実質的な利用可能容量）を返す。

    アルゴリズム：
      - すでに処理済みの直方体群(disjoint_boxes)を持っておく
      - 新しい fb を追加するとき、既存の disjoint_boxes との重なりを
        subtract_box_general でどんどん削っていく
      - 最終的に重複しない直方体群の総体積を計算
    """
    disjoint_boxes: List[FreeBox] = []

    for fb in fb_list:
        # この fb が、すでに追加済みの disjoint_boxes と重ならないように分割していく
        fragments: List[FreeBox] = [fb]

        for used in disjoint_boxes:
            new_fragments: List[FreeBox] = []
            ob = OccupiedBox(
                x=used.x,
                y=used.y,
                z=used.z,
                w=used.W,
                d=used.D,
                h=used.H,
            )
            for frag in fragments:
                # frag から used の領域を削る（重なり分を除く）
                new_fragments.extend(subtract_box_general(frag, ob))
            fragments = new_fragments
            if not fragments:
                break

        # 残った fragments は disjoint_boxes と重なっていない
        disjoint_boxes.extend(fragments)

    # 最終的な非重複直方体群の体積総和
    total_vol = 0
    for b in disjoint_boxes:
        total_vol += b.W * b.D * b.H
    return total_vol


def visualize_with_plotly(
    placed: List[PlacedItem],
    initial_boxes: List[FreeBox],
):
    import plotly.graph_objects as go
    from collections import defaultdict

    overall_g = compute_g_value(placed)

    placed_by_container = defaultdict(list)
    for p in placed:
        placed_by_container[p.container_id].append(p)

    boxes_by_container = defaultdict(list)
    for fb in initial_boxes:
        boxes_by_container[fb.container_id].append(fb)

    # ★ コンテナごとの「総容量」と「積載容量」を計算
    container_capacity = {}   # コンテナの総容量（初期 FreeBox の体積：重なり除去後）
    container_used = {}       # コンテナに積まれた荷物の体積合計

    for cid, fb_list in boxes_by_container.items():
        # ★ 重なりを除いた「実際に使える容積」
        cap = compute_usable_volume_for_container(fb_list)
        container_capacity[cid] = cap

    for cid, plist in placed_by_container.items():
        used = 0
        for p in plist:
            used += p.w * p.d * p.h
        container_used[cid] = used

    color_map = {
        "hard":   "red",
        "soft":   "blue",
        "box":    "green",
        "boston": "orange",
    }
    label_map = {
        "hard":   "ハードケース",
        "soft":   "ソフトケース",
        "box":    "段ボール",
        "boston": "ボストンバッグ",
    }

    container_ids = sorted(
        set(list(placed_by_container.keys()) + list(boxes_by_container.keys()))
    )

    dummy_x, dummy_y, dummy_z = 1495,    0,   0
    dummy_w, dummy_d, dummy_h =  425, 1400, 510

    for container_id in container_ids:
        fig = go.Figure()
        fb_list = boxes_by_container.get(container_id, [])

        if fb_list:
            min_x = min(fb.x for fb in fb_list)
            min_y = min(fb.y for fb in fb_list)
            min_z = min(fb.z for fb in fb_list)
            max_x = max(fb.x + fb.W for fb in fb_list)
            max_y = max(fb.y + fb.D for fb in fb_list)
            max_z = max(fb.z + fb.H for fb in fb_list)
        else:
            xs, ys, zs = [], [], []
            for p in placed_by_container[container_id]:
                xs.extend([p.x, p.x + p.w])
                ys.extend([p.y, p.y + p.d])
                zs.extend([p.z, p.z + p.h])
            xs.extend([dummy_x, dummy_x + dummy_w])
            ys.extend([dummy_y, dummy_y + dummy_d])
            zs.extend([dummy_z, dummy_z + dummy_h])

            min_x = min(xs) if xs else 0
            max_x = max(xs) if xs else 100
            min_y = min(ys) if ys else 0
            max_y = max(ys) if ys else 100
            min_z = min(zs) if zs else 0
            max_z = max(zs) if zs else 100

        placed_list = placed_by_container.get(container_id, [])
        if placed_list:
            container_max_zh = max(p.z + p.h for p in placed_list)
        else:
            container_max_zh = 0.0

        # ★ このコンテナの充填率（0〜100%）
        cap = container_capacity.get(container_id, 0)
        used = container_used.get(container_id, 0)
        if cap > 0:
            fill_ratio = used / cap * 100.0
        else:
            fill_ratio = 0.0

        used_kind_legend = set()
        dummy_legend_used = False

        dx, dy, dz = dummy_x, dummy_y, dummy_z
        dw, dd, dh = dummy_w, dummy_d, dummy_h

        fig.add_trace(
            go.Mesh3d(
                x=[dx, dx+dw, dx+dw, dx,   dx, dx+dw, dx+dw, dx],
                y=[dy, dy,    dy+dd, dy+dd, dy, dy,    dy+dd, dy+dd],
                z=[dz, dz,    dz,    dz,    dz+dh, dz+dh, dz+dh, dz+dh],
                i=[0, 0, 0, 4, 4, 4, 1, 1, 2, 5, 6, 7],
                j=[1, 2, 3, 5, 6, 7, 5, 6, 3, 6, 7, 4],
                k=[2, 3, 0, 6, 7, 4, 6, 3, 0, 7, 4, 5],
                opacity=0.3,
                color="darkgrey",
                name="荷物禁止エリア",
                showlegend=(not dummy_legend_used),
                legendgroup="dummy",
                showscale=False,
            )
        )
        dummy_legend_used = True

        for p in placed_list:
            cx, cy, cz = p.x, p.y, p.z
            w, d, h = p.w, p.d, p.h

            kind = p.kind
            color = color_map.get(kind, "gray")
            label = label_map.get(kind, kind)

            show_legend_this = kind not in used_kind_legend

            fig.add_trace(
                go.Mesh3d(
                    x=[cx, cx+w, cx+w, cx,   cx, cx+w, cx+w, cx],
                    y=[cy, cy,   cy+d, cy+d, cy, cy,   cy+d, cy+d],
                    z=[cz, cz,   cz,   cz,   cz+h, cz+h, cz+h, cz+h],
                    i=[0, 0, 0, 4, 4, 4, 1, 1, 2, 5, 6, 7],
                    j=[1, 2, 3, 5, 6, 7, 5, 6, 3, 6, 7, 4],
                    k=[2, 3, 0, 6, 7, 4, 6, 3, 0, 7, 4, 5],
                    opacity=0.5,
                    color=color,
                    name=label,
                    showlegend=show_legend_this,
                    legendgroup=kind,
                    showscale=False,
                )
            )

            if show_legend_this:
                used_kind_legend.add(kind)
        
        # ★ タイトルに充填率を追加
        fig.update_layout(
            scene=dict(
                xaxis_title="X",
                yaxis_title="Y",
                zaxis_title="Z",
                xaxis=dict(range=[min_x, max_x]),
                yaxis=dict(range=[min_y, max_y]),
                zaxis=dict(range=[min_z, max_z]),
                aspectmode="data",
            ),
            title=(
                f"3D パッキング結果（コンテナ {container_id}）"
                f"<br>全体 g値 = {overall_g:.0f}, "
                f"このコンテナの荷物の天井位置 = {container_max_zh:.0f}, "
                f"充填率 = {fill_ratio:.1f}%"
            ),
        )

        # ★ 追加：PNG 保存
        fig.write_image(f"container_{container_id}_astar.png", scale=2)

        fig.show()


def visualize_ground_items_with_plotly(
    placed: List[PlacedItem],
    initial_boxes: List[FreeBox],
):
    """z=0 の荷物だけ Plotly で可視化"""
    import plotly.graph_objects as go
    from collections import defaultdict

    # z=0 の荷物だけ抽出
    ground_placed = [p for p in placed if p.z == 0]

    # 何もなければ何もしない
    if not ground_placed:
        print("z=0 の荷物がありません。")
        return

    overall_g = compute_g_value(ground_placed)

    placed_by_container = defaultdict(list)
    for p in ground_placed:
        placed_by_container[p.container_id].append(p)

    boxes_by_container = defaultdict(list)
    for fb in initial_boxes:
        boxes_by_container[fb.container_id].append(fb)

    # コンテナごとの容量・使用量（ここでは z=0 の荷物のみで使用量を計算）
    container_capacity = {}
    container_used = {}

    for cid, fb_list in boxes_by_container.items():
        cap = compute_usable_volume_for_container(fb_list)
        container_capacity[cid] = cap

    for cid, plist in placed_by_container.items():
        used = 0
        for p in plist:
            used += p.w * p.d * p.h
        container_used[cid] = used

    color_map = {
        "hard":   "red",
        "soft":   "blue",
        "box":    "green",
        "boston": "orange",
    }
    label_map = {
        "hard":   "ハードケース",
        "soft":   "ソフトケース",
        "box":    "段ボール",
        "boston": "ボストンバッグ",
    }

    container_ids = sorted(
        set(list(placed_by_container.keys()) + list(boxes_by_container.keys()))
    )

    dummy_x, dummy_y, dummy_z = 1495,    0,   0
    dummy_w, dummy_d, dummy_h =  425, 1400, 510

    for container_id in container_ids:
        fig = go.Figure()
        fb_list = boxes_by_container.get(container_id, [])

        if fb_list:
            min_x = min(fb.x for fb in fb_list)
            min_y = min(fb.y for fb in fb_list)
            min_z = min(fb.z for fb in fb_list)
            max_x = max(fb.x + fb.W for fb in fb_list)
            max_y = max(fb.y + fb.D for fb in fb_list)
            max_z = max(fb.z + fb.H for fb in fb_list)
        else:
            xs, ys, zs = [], [], []
            for p in placed_by_container[container_id]:
                xs.extend([p.x, p.x + p.w])
                ys.extend([p.y, p.y + p.d])
                zs.extend([p.z, p.z + p.h])
            xs.extend([dummy_x, dummy_x + dummy_w])
            ys.extend([dummy_y, dummy_y + dummy_d])
            zs.extend([dummy_z, dummy_z + dummy_h])

            min_x = min(xs) if xs else 0
            max_x = max(xs) if xs else 100
            min_y = min(ys) if ys else 0
            max_y = max(ys) if ys else 100
            min_z = min(zs) if zs else 0
            max_z = max(zs) if zs else 100

        placed_list = placed_by_container.get(container_id, [])
        if placed_list:
            container_max_zh = max(p.z + p.h for p in placed_list)
        else:
            container_max_zh = 0.0

        cap = container_capacity.get(container_id, 0)
        used = container_used.get(container_id, 0)
        if cap > 0:
            fill_ratio = used / cap * 100.0
        else:
            fill_ratio = 0.0

        used_kind_legend = set()
        dummy_legend_used = False

        dx, dy, dz = dummy_x, dummy_y, dummy_z
        dw, dd, dh = dummy_w, dummy_d, dummy_h

        fig.add_trace(
            go.Mesh3d(
                x=[dx, dx+dw, dx+dw, dx,   dx, dx+dw, dx+dw, dx],
                y=[dy, dy,    dy+dd, dy+dd, dy, dy,    dy+dd, dy+dd],
                z=[dz, dz,    dz,    dz,    dz+dh, dz+dh, dz+dh, dz+dh],
                i=[0, 0, 0, 4, 4, 4, 1, 1, 2, 5, 6, 7],
                j=[1, 2, 3, 5, 6, 7, 5, 6, 3, 6, 7, 4],
                k=[2, 3, 0, 6, 7, 4, 6, 3, 0, 7, 4, 5],
                opacity=0.3,
                color="darkgrey",
                name="荷物禁止エリア",
                showlegend=(not dummy_legend_used),
                legendgroup="dummy",
                showscale=False,
            )
        )
        dummy_legend_used = True

        for p in placed_list:
            cx, cy, cz = p.x, p.y, p.z
            w, d, h = p.w, p.d, p.h

            kind = p.kind
            color = color_map.get(kind, "gray")
            label = label_map.get(kind, kind)

            show_legend_this = kind not in used_kind_legend

            fig.add_trace(
                go.Mesh3d(
                    x=[cx, cx+w, cx+w, cx,   cx, cx+w, cx+w, cx],
                    y=[cy, cy,   cy+d, cy+d, cy, cy,   cy+d, cy+d],
                    z=[cz, cz,   cz,   cz,   cz+h, cz+h, cz+h, cz+h],
                    i=[0, 0, 0, 4, 4, 4, 1, 1, 2, 5, 6, 7],
                    j=[1, 2, 3, 5, 6, 7, 5, 6, 3, 6, 7, 4],
                    k=[2, 3, 0, 6, 7, 4, 6, 3, 0, 7, 4, 5],
                    opacity=0.5,
                    color=color,
                    name=label,
                    showlegend=show_legend_this,
                    legendgroup=kind,
                    showscale=False,
                )
            )

            if show_legend_this:
                used_kind_legend.add(kind)

        fig.update_layout(
            scene=dict(
                xaxis_title="X",
                yaxis_title="Y",
                zaxis_title="Z",
                xaxis=dict(range=[min_x, max_x]),
                yaxis=dict(range=[min_y, max_y]),
                zaxis=dict(range=[min_z, max_z]),
                aspectmode="data",
            ),
            title=(
                f"z=0 の荷物のみ可視化（コンテナ {container_id}）"
                f"<br>g値(ground) = {overall_g:.0f}, "
                f"このコンテナの荷物の天井位置(z=0のみ) = {container_max_zh:.0f}, "
                f"充填率(groundのみ) = {fill_ratio:.1f}%"
            ),
        )

        # 必要なら PNG 保存
        fig.write_image(f"container_{container_id}_ground_only.png", scale=2)

        fig.show()


# =========================
# 実行
# =========================

if __name__ == "__main__":
    # ★ 乱数シード固定（好きな値でOK）
    random.seed(0)

    initial_free_boxes = []
    for cid in range(5):
        initial_free_boxes.extend(create_container_boxes_l_shape(cid))

    excel_path = "./羽田手荷物サンプルデータ 1 1.xlsx"
    items_from_excel = load_items_from_excel(excel_path)

    root = make_initial_node(items_from_excel, initial_free_boxes)

    # A* で探索（分岐は各ステップ最大2つ）
    # best_astar = run_a_star(root)
    # A* + 経路近傍のローカル改善で探索
    best_astar = solve_with_local_improve(
        root,
        time_limit_sec=180.0,
        greedy_max_steps=100_000,
    )


    # 参考：ビームサーチ幅2（必要なら）
    # best_beam = run_beam_search_width2(root)

    for p in best_astar.placed_items:
        print(
            f"[A*] ID={p.id}, kind={p.kind}, "
            f"size=({p.w},{p.d},{p.h}), "
            f"pos=({p.x},{p.y},{p.z}), "
            f"container={p.container_id}"
        )

    visualize_with_plotly(best_astar.placed_items, initial_free_boxes)
    visualize_ground_items_with_plotly(best_astar.placed_items, initial_free_boxes)
    print("done")

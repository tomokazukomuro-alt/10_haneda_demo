import csv
import io
import logging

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

# オリジナルHTML(packing_3d_astar_offline.html)のPACKEDデータを固定値として使用
FIXED_ITEMS = [
    {"id": 23, "kind": "hard", "w": 510, "d": 750, "h": 290, "x": 0, "y": 0, "z": 0, "cid": 0, "order": 1},
    {"id": 24, "kind": "hard", "w": 480, "d": 720, "h": 280, "x": 510, "y": 0, "z": 0, "cid": 0, "order": 2},
    {"id": 15, "kind": "hard", "w": 500, "d": 750, "h": 290, "x": 995, "y": 0, "z": 0, "cid": 0, "order": 3},
    {"id": 2, "kind": "hard", "w": 740, "d": 510, "h": 290, "x": 0, "y": 750, "z": 0, "cid": 0, "order": 4},
    {"id": 34, "kind": "hard", "w": 750, "d": 500, "h": 290, "x": 740, "y": 750, "z": 0, "cid": 0, "order": 5},
    {"id": 40, "kind": "hard", "w": 400, "d": 600, "h": 260, "x": 595, "y": 0, "z": 280, "cid": 0, "order": 6},
    {"id": 42, "kind": "hard", "w": 550, "d": 400, "h": 210, "x": 45, "y": 0, "z": 290, "cid": 0, "order": 7},
    {"id": 52, "kind": "soft", "w": 400, "d": 630, "h": 220, "x": 1095, "y": 0, "z": 290, "cid": 0, "order": 8},
    {"id": 50, "kind": "hard", "w": 550, "d": 390, "h": 200, "x": 0, "y": 400, "z": 290, "cid": 0, "order": 9},
    {"id": 57, "kind": "soft", "w": 500, "d": 800, "h": 370, "x": 550, "y": 600, "z": 290, "cid": 0, "order": 10},
    {"id": 79, "kind": "soft", "w": 420, "d": 580, "h": 200, "x": 1050, "y": 630, "z": 290, "cid": 0, "order": 11},
    {"id": 77, "kind": "soft", "w": 510, "d": 370, "h": 200, "x": 0, "y": 790, "z": 290, "cid": 0, "order": 12},
    {"id": 68, "kind": "soft", "w": 550, "d": 770, "h": 310, "x": 0, "y": 400, "z": 490, "cid": 0, "order": 13},
    {"id": 70, "kind": "soft", "w": 520, "d": 380, "h": 280, "x": 0, "y": 0, "z": 500, "cid": 0, "order": 14},
    {"id": 76, "kind": "soft", "w": 770, "d": 550, "h": 290, "x": 995, "y": 0, "z": 510, "cid": 0, "order": 15},
    {"id": 71, "kind": "soft", "w": 600, "d": 830, "h": 260, "x": 1050, "y": 550, "z": 510, "cid": 0, "order": 16},
    {"id": 105, "kind": "box", "w": 250, "d": 320, "h": 230, "x": 1650, "y": 550, "z": 510, "cid": 0, "order": 17},
    {"id": 104, "kind": "box", "w": 250, "d": 320, "h": 230, "x": 1650, "y": 870, "z": 510, "cid": 0, "order": 18},
    {"id": 84, "kind": "soft", "w": 380, "d": 520, "h": 270, "x": 615, "y": 0, "z": 540, "cid": 0, "order": 19},
    {"id": 99, "kind": "soft", "w": 500, "d": 690, "h": 230, "x": 550, "y": 550, "z": 660, "cid": 0, "order": 20},
    {"id": 55, "kind": "soft", "w": 350, "d": 550, "h": 230, "x": 1050, "y": 550, "z": 770, "cid": 0, "order": 21},
    {"id": 96, "kind": "soft", "w": 510, "d": 710, "h": 200, "x": 1410, "y": 550, "z": 770, "cid": 0, "order": 22},
    {"id": 103, "kind": "box", "w": 320, "d": 250, "h": 230, "x": 1050, "y": 1100, "z": 770, "cid": 0, "order": 23},
    {"id": 74, "kind": "soft", "w": 510, "d": 370, "h": 300, "x": 0, "y": 0, "z": 780, "cid": 0, "order": 24},
    {"id": 114, "kind": "box", "w": 350, "d": 550, "h": 500, "x": 995, "y": 0, "z": 800, "cid": 0, "order": 25},
    {"id": 115, "kind": "box", "w": 350, "d": 550, "h": 500, "x": 1570, "y": 0, "z": 800, "cid": 0, "order": 26},
    {"id": 116, "kind": "box", "w": 550, "d": 350, "h": 500, "x": 0, "y": 370, "z": 800, "cid": 0, "order": 27},
    {"id": 112, "kind": "box", "w": 450, "d": 350, "h": 400, "x": 100, "y": 720, "z": 800, "cid": 0, "order": 28},
    {"id": 108, "kind": "box", "w": 380, "d": 270, "h": 290, "x": 170, "y": 1070, "z": 800, "cid": 0, "order": 29},
    {"id": 111, "kind": "box", "w": 450, "d": 350, "h": 400, "x": 545, "y": 0, "z": 810, "cid": 0, "order": 30},
    {"id": 130, "kind": "boston", "w": 330, "d": 650, "h": 300, "x": 665, "y": 350, "z": 890, "cid": 0, "order": 31},
    {"id": 32, "kind": "hard", "w": 500, "d": 700, "h": 290, "x": 0, "y": 0, "z": 0, "cid": 1, "order": 32},
    {"id": 16, "kind": "hard", "w": 490, "d": 700, "h": 280, "x": 500, "y": 0, "z": 0, "cid": 1, "order": 33},
    {"id": 5, "kind": "hard", "w": 490, "d": 720, "h": 270, "x": 990, "y": 0, "z": 0, "cid": 1, "order": 34},
    {"id": 10, "kind": "hard", "w": 720, "d": 490, "h": 280, "x": 0, "y": 700, "z": 0, "cid": 1, "order": 35},
    {"id": 31, "kind": "hard", "w": 700, "d": 480, "h": 280, "x": 795, "y": 720, "z": 0, "cid": 1, "order": 36},
    {"id": 101, "kind": "box", "w": 270, "d": 200, "h": 130, "x": 0, "y": 1200, "z": 0, "cid": 1, "order": 37},
    {"id": 102, "kind": "box", "w": 270, "d": 200, "h": 130, "x": 1225, "y": 1200, "z": 0, "cid": 1, "order": 38},
    {"id": 20, "kind": "hard", "w": 400, "d": 630, "h": 280, "x": 1095, "y": 0, "z": 270, "cid": 1, "order": 39},
    {"id": 39, "kind": "hard", "w": 590, "d": 420, "h": 260, "x": 505, "y": 0, "z": 280, "cid": 1, "order": 40},
    {"id": 41, "kind": "hard", "w": 570, "d": 430, "h": 250, "x": 525, "y": 420, "z": 280, "cid": 1, "order": 41},
    {"id": 36, "kind": "hard", "w": 400, "d": 570, "h": 230, "x": 1095, "y": 630, "z": 280, "cid": 1, "order": 42},
    {"id": 44, "kind": "hard", "w": 410, "d": 550, "h": 220, "x": 305, "y": 850, "z": 280, "cid": 1, "order": 43},
    {"id": 46, "kind": "hard", "w": 380, "d": 550, "h": 250, "x": 715, "y": 850, "z": 280, "cid": 1, "order": 44},
    {"id": 59, "kind": "soft", "w": 480, "d": 700, "h": 320, "x": 25, "y": 0, "z": 290, "cid": 1, "order": 45},
    {"id": 85, "kind": "soft", "w": 500, "d": 700, "h": 290, "x": 25, "y": 700, "z": 500, "cid": 1, "order": 46},
    {"id": 91, "kind": "soft", "w": 820, "d": 590, "h": 320, "x": 1100, "y": 630, "z": 510, "cid": 1, "order": 47},
    {"id": 98, "kind": "soft", "w": 550, "d": 770, "h": 260, "x": 550, "y": 630, "z": 530, "cid": 1, "order": 48},
    {"id": 65, "kind": "soft", "w": 450, "d": 630, "h": 300, "x": 550, "y": 0, "z": 540, "cid": 1, "order": 49},
    {"id": 100, "kind": "soft", "w": 750, "d": 540, "h": 280, "x": 1170, "y": 0, "z": 550, "cid": 1, "order": 50},
    {"id": 66, "kind": "soft", "w": 500, "d": 690, "h": 290, "x": 50, "y": 0, "z": 610, "cid": 1, "order": 51},
    {"id": 117, "kind": "box", "w": 550, "d": 350, "h": 500, "x": 550, "y": 630, "z": 790, "cid": 1, "order": 52},
    {"id": 118, "kind": "box", "w": 300, "d": 700, "h": 600, "x": 0, "y": 690, "z": 790, "cid": 1, "order": 53},
    {"id": 119, "kind": "box", "w": 700, "d": 300, "h": 600, "x": 300, "y": 980, "z": 790, "cid": 1, "order": 54},
    {"id": 134, "kind": "boston", "w": 850, "d": 430, "h": 390, "x": 1070, "y": 0, "z": 830, "cid": 1, "order": 55},
    {"id": 128, "kind": "boston", "w": 710, "d": 360, "h": 330, "x": 1210, "y": 430, "z": 830, "cid": 1, "order": 56},
    {"id": 140, "kind": "boston", "w": 770, "d": 390, "h": 360, "x": 1000, "y": 980, "z": 830, "cid": 1, "order": 57},
    {"id": 136, "kind": "boston", "w": 310, "d": 620, "h": 280, "x": 550, "y": 0, "z": 840, "cid": 1, "order": 58},
    {"id": 121, "kind": "boston", "w": 310, "d": 640, "h": 310, "x": 0, "y": 0, "z": 900, "cid": 1, "order": 59},
    {"id": 30, "kind": "hard", "w": 490, "d": 680, "h": 270, "x": 95, "y": 0, "z": 0, "cid": 2, "order": 60},
    {"id": 11, "kind": "hard", "w": 450, "d": 680, "h": 300, "x": 585, "y": 0, "z": 0, "cid": 2, "order": 61},
    {"id": 4, "kind": "hard", "w": 460, "d": 680, "h": 300, "x": 1035, "y": 0, "z": 0, "cid": 2, "order": 62},
    {"id": 7, "kind": "hard", "w": 510, "d": 700, "h": 260, "x": 0, "y": 680, "z": 0, "cid": 2, "order": 63},
    {"id": 21, "kind": "hard", "w": 510, "d": 710, "h": 250, "x": 515, "y": 680, "z": 0, "cid": 2, "order": 64},
    {"id": 29, "kind": "hard", "w": 470, "d": 700, "h": 280, "x": 1025, "y": 680, "z": 0, "cid": 2, "order": 65},
    {"id": 9, "kind": "hard", "w": 450, "d": 660, "h": 280, "x": 510, "y": 680, "z": 250, "cid": 2, "order": 66},
    {"id": 25, "kind": "hard", "w": 440, "d": 690, "h": 270, "x": 70, "y": 680, "z": 260, "cid": 2, "order": 67},
    {"id": 33, "kind": "hard", "w": 450, "d": 680, "h": 250, "x": 135, "y": 0, "z": 270, "cid": 2, "order": 68},
    {"id": 22, "kind": "hard", "w": 490, "d": 440, "h": 220, "x": 1005, "y": 680, "z": 280, "cid": 2, "order": 69},
    {"id": 87, "kind": "soft", "w": 850, "d": 610, "h": 320, "x": 645, "y": 0, "z": 300, "cid": 2, "order": 70},
    {"id": 78, "kind": "soft", "w": 530, "d": 740, "h": 310, "x": 965, "y": 610, "z": 500, "cid": 2, "order": 71},
    {"id": 51, "kind": "soft", "w": 410, "d": 600, "h": 280, "x": 1510, "y": 600, "z": 510, "cid": 2, "order": 72},
    {"id": 97, "kind": "soft", "w": 430, "d": 590, "h": 350, "x": 0, "y": 0, "z": 520, "cid": 2, "order": 73},
    {"id": 62, "kind": "soft", "w": 430, "d": 590, "h": 280, "x": 5, "y": 590, "z": 530, "cid": 2, "order": 74},
    {"id": 69, "kind": "soft", "w": 530, "d": 740, "h": 280, "x": 435, "y": 610, "z": 530, "cid": 2, "order": 75},
    {"id": 92, "kind": "soft", "w": 700, "d": 500, "h": 290, "x": 430, "y": 0, "z": 620, "cid": 2, "order": 76},
    {"id": 56, "kind": "soft", "w": 650, "d": 600, "h": 250, "x": 1270, "y": 0, "z": 620, "cid": 2, "order": 77},
    {"id": 53, "kind": "soft", "w": 350, "d": 560, "h": 240, "x": 1570, "y": 600, "z": 790, "cid": 2, "order": 78},
    {"id": 131, "kind": "boston", "w": 820, "d": 410, "h": 370, "x": 430, "y": 500, "z": 810, "cid": 2, "order": 79},
    {"id": 110, "kind": "box", "w": 350, "d": 450, "h": 400, "x": 0, "y": 600, "z": 810, "cid": 2, "order": 80},
    {"id": 123, "kind": "boston", "w": 810, "d": 410, "h": 370, "x": 760, "y": 910, "z": 810, "cid": 2, "order": 81},
    {"id": 137, "kind": "boston", "w": 690, "d": 350, "h": 320, "x": 70, "y": 1050, "z": 810, "cid": 2, "order": 82},
    {"id": 122, "kind": "boston", "w": 350, "d": 590, "h": 300, "x": 80, "y": 0, "z": 870, "cid": 2, "order": 83},
    {"id": 133, "kind": "boston", "w": 720, "d": 360, "h": 330, "x": 1200, "y": 0, "z": 870, "cid": 2, "order": 84},
    {"id": 125, "kind": "boston", "w": 250, "d": 500, "h": 230, "x": 1250, "y": 360, "z": 870, "cid": 2, "order": 85},
    {"id": 138, "kind": "boston", "w": 640, "d": 320, "h": 290, "x": 430, "y": 0, "z": 910, "cid": 2, "order": 86},
    {"id": 19, "kind": "hard", "w": 480, "d": 730, "h": 260, "x": 0, "y": 0, "z": 0, "cid": 3, "order": 87},
    {"id": 8, "kind": "hard", "w": 450, "d": 660, "h": 300, "x": 480, "y": 0, "z": 0, "cid": 3, "order": 88},
    {"id": 13, "kind": "hard", "w": 470, "d": 680, "h": 280, "x": 1025, "y": 0, "z": 0, "cid": 3, "order": 89},
    {"id": 17, "kind": "hard", "w": 460, "d": 670, "h": 290, "x": 700, "y": 680, "z": 0, "cid": 3, "order": 90},
    {"id": 54, "kind": "soft", "w": 330, "d": 540, "h": 270, "x": 1160, "y": 680, "z": 0, "cid": 3, "order": 91},
    {"id": 27, "kind": "hard", "w": 700, "d": 460, "h": 280, "x": 0, "y": 730, "z": 0, "cid": 3, "order": 92},
    {"id": 14, "kind": "hard", "w": 430, "d": 660, "h": 280, "x": 50, "y": 0, "z": 260, "cid": 3, "order": 93},
    {"id": 45, "kind": "hard", "w": 390, "d": 620, "h": 260, "x": 930, "y": 0, "z": 280, "cid": 3, "order": 94},
    {"id": 47, "kind": "hard", "w": 560, "d": 360, "h": 240, "x": 0, "y": 660, "z": 280, "cid": 3, "order": 95},
    {"id": 49, "kind": "hard", "w": 550, "d": 350, "h": 250, "x": 150, "y": 1020, "z": 280, "cid": 3, "order": 96},
    {"id": 43, "kind": "hard", "w": 560, "d": 400, "h": 210, "x": 930, "y": 620, "z": 290, "cid": 3, "order": 97},
    {"id": 48, "kind": "hard", "w": 570, "d": 370, "h": 220, "x": 700, "y": 1020, "z": 290, "cid": 3, "order": 98},
    {"id": 80, "kind": "soft", "w": 450, "d": 630, "h": 320, "x": 480, "y": 0, "z": 300, "cid": 3, "order": 99},
    {"id": 73, "kind": "soft", "w": 580, "d": 800, "h": 330, "x": 1320, "y": 0, "z": 510, "cid": 3, "order": 100},
    {"id": 82, "kind": "soft", "w": 810, "d": 580, "h": 260, "x": 700, "y": 800, "z": 510, "cid": 3, "order": 101},
    {"id": 64, "kind": "soft", "w": 400, "d": 560, "h": 210, "x": 1520, "y": 800, "z": 510, "cid": 3, "order": 102},
    {"id": 63, "kind": "soft", "w": 530, "d": 740, "h": 260, "x": 170, "y": 660, "z": 530, "cid": 3, "order": 103},
    {"id": 75, "kind": "soft", "w": 700, "d": 500, "h": 250, "x": 0, "y": 0, "z": 620, "cid": 3, "order": 104},
    {"id": 81, "kind": "soft", "w": 510, "d": 710, "h": 270, "x": 700, "y": 0, "z": 620, "cid": 3, "order": 105},
    {"id": 72, "kind": "soft", "w": 750, "d": 540, "h": 210, "x": 700, "y": 800, "z": 770, "cid": 3, "order": 106},
    {"id": 94, "kind": "soft", "w": 430, "d": 590, "h": 280, "x": 1450, "y": 800, "z": 770, "cid": 3, "order": 107},
    {"id": 90, "kind": "soft", "w": 690, "d": 500, "h": 200, "x": 10, "y": 500, "z": 790, "cid": 3, "order": 108},
    {"id": 83, "kind": "soft", "w": 510, "d": 370, "h": 290, "x": 190, "y": 1000, "z": 790, "cid": 3, "order": 109},
    {"id": 132, "kind": "boston", "w": 370, "d": 740, "h": 340, "x": 1210, "y": 0, "z": 840, "cid": 3, "order": 110},
    {"id": 126, "kind": "boston", "w": 340, "d": 670, "h": 310, "x": 1580, "y": 0, "z": 840, "cid": 3, "order": 111},
    {"id": 135, "kind": "boston", "w": 670, "d": 340, "h": 310, "x": 30, "y": 0, "z": 870, "cid": 3, "order": 112},
    {"id": 124, "kind": "boston", "w": 320, "d": 640, "h": 290, "x": 700, "y": 0, "z": 890, "cid": 3, "order": 113},
    {"id": 18, "kind": "hard", "w": 450, "d": 670, "h": 290, "x": 0, "y": 0, "z": 0, "cid": 4, "order": 114},
    {"id": 26, "kind": "hard", "w": 440, "d": 690, "h": 280, "x": 625, "y": 0, "z": 0, "cid": 4, "order": 115},
    {"id": 3, "kind": "hard", "w": 430, "d": 690, "h": 300, "x": 1065, "y": 0, "z": 0, "cid": 4, "order": 116},
    {"id": 6, "kind": "hard", "w": 470, "d": 700, "h": 270, "x": 0, "y": 690, "z": 0, "cid": 4, "order": 117},
    {"id": 12, "kind": "hard", "w": 450, "d": 700, "h": 280, "x": 470, "y": 690, "z": 0, "cid": 4, "order": 118},
    {"id": 1, "kind": "hard", "w": 470, "d": 690, "h": 260, "x": 920, "y": 690, "z": 0, "cid": 4, "order": 119},
    {"id": 28, "kind": "hard", "w": 450, "d": 680, "h": 270, "x": 920, "y": 690, "z": 260, "cid": 4, "order": 120},
    {"id": 35, "kind": "hard", "w": 450, "d": 680, "h": 250, "x": 0, "y": 670, "z": 270, "cid": 4, "order": 121},
    {"id": 38, "kind": "hard", "w": 450, "d": 620, "h": 250, "x": 450, "y": 0, "z": 280, "cid": 4, "order": 122},
    {"id": 37, "kind": "hard", "w": 430, "d": 620, "h": 250, "x": 450, "y": 620, "z": 280, "cid": 4, "order": 123},
    {"id": 61, "kind": "soft", "w": 450, "d": 620, "h": 200, "x": 0, "y": 0, "z": 290, "cid": 4, "order": 124},
    {"id": 60, "kind": "soft", "w": 440, "d": 690, "h": 310, "x": 930, "y": 0, "z": 300, "cid": 4, "order": 125},
    {"id": 58, "kind": "soft", "w": 550, "d": 750, "h": 350, "x": 1370, "y": 0, "z": 510, "cid": 4, "order": 126},
    {"id": 88, "kind": "soft", "w": 520, "d": 720, "h": 280, "x": 0, "y": 0, "z": 530, "cid": 4, "order": 127},
    {"id": 120, "kind": "box", "w": 300, "d": 700, "h": 600, "x": 560, "y": 0, "z": 530, "cid": 4, "order": 128},
    {"id": 93, "kind": "soft", "w": 470, "d": 650, "h": 270, "x": 670, "y": 710, "z": 530, "cid": 4, "order": 129},
    {"id": 89, "kind": "soft", "w": 670, "d": 480, "h": 340, "x": 0, "y": 750, "z": 530, "cid": 4, "order": 130},
    {"id": 86, "kind": "soft", "w": 770, "d": 550, "h": 220, "x": 1150, "y": 750, "z": 530, "cid": 4, "order": 131},
    {"id": 67, "kind": "soft", "w": 510, "d": 710, "h": 310, "x": 860, "y": 0, "z": 610, "cid": 4, "order": 132},
    {"id": 95, "kind": "soft", "w": 780, "d": 560, "h": 220, "x": 1140, "y": 750, "z": 750, "cid": 4, "order": 133},
    {"id": 113, "kind": "box", "w": 450, "d": 350, "h": 400, "x": 670, "y": 710, "z": 800, "cid": 4, "order": 134},
    {"id": 109, "kind": "box", "w": 380, "d": 270, "h": 290, "x": 670, "y": 1060, "z": 800, "cid": 4, "order": 135},
    {"id": 106, "kind": "box", "w": 380, "d": 270, "h": 290, "x": 180, "y": 0, "z": 810, "cid": 4, "order": 136},
    {"id": 107, "kind": "box", "w": 270, "d": 380, "h": 290, "x": 290, "y": 270, "z": 810, "cid": 4, "order": 137},
    {"id": 129, "kind": "boston", "w": 360, "d": 710, "h": 330, "x": 1560, "y": 0, "z": 860, "cid": 4, "order": 138},
    {"id": 127, "kind": "boston", "w": 360, "d": 720, "h": 330, "x": 200, "y": 650, "z": 870, "cid": 4, "order": 139},
    {"id": 139, "kind": "boston", "w": 520, "d": 260, "h": 240, "x": 1040, "y": 0, "z": 920, "cid": 4, "order": 140},
]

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
    logger.info("固定値レスポンス返却: %d件", len(FIXED_ITEMS))
    return {"items": FIXED_ITEMS}

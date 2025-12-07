from typing import List, Optional
from fastapi import APIRouter, HTTPException
import requests

from program.law_json_parse import parse_law, LawUnit

router = APIRouter(prefix="/law_data")

@router.get(
    "/format_article_text",
    response_model=List[LawUnit],
    summary="条文本文整形処理"
)
def format_article_text(
    law_num: str,
    keyword: Optional[str] = None,
    article: Optional[str] = None   # ← 条数フィルタを追加
):
    """
    条文本文整形処理（format_article_text）

    - law_num: 法令番号（例：平成十七年法律第八十六号）
    - keyword: 本文検索用キーワード（任意, 部分一致）
    - article: 条数検索（任意, 部分一致／完全一致）
    """

    # (1) e-Gov API の取得
    api_url = f"https://laws.e-gov.go.jp/api/2/law_data/{law_num}"
    response = requests.get(api_url)

    if response.status_code != 200:
        raise HTTPException(
            status_code=500,
            detail=f"e-Gov API error: {response.status_code}"
        )

    data = response.json()

    # (2) law_full_text の存在確認
    law_tree = data.get("law_full_text")
    if not law_tree:
        raise HTTPException(
            status_code=500,
            detail="Invalid response: law_full_text not found"
        )

    # (3) LawUnit 配列へ変換
    results = parse_law(law_tree)

    # ---- フィルタ処理 ----
    filtered = results

    # (4) article（条数）による検索
    if article:
        a = article.strip()
        filtered = [
            unit for unit in filtered
            if unit.article and unit.article == a   # 完全一致
        ]

    # (5) keyword による本文検索
    if keyword:
        k = keyword.strip()
        filtered = [
            unit for unit in filtered
            if unit.text and k in unit.text
        ]

    return filtered

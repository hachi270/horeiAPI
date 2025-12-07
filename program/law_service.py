from fastapi import FastAPI, HTTPException, Query, APIRouter
from pydantic import BaseModel, Field
import requests
import datetime
from concurrent.futures import ThreadPoolExecutor
import asyncio
from urllib.parse import quote

router = APIRouter(prefix="/laws", tags=["laws"])

# ------------------------------
# レスポンスモデル
# ------------------------------
class LawItem(BaseModel):
    law_title: str = Field(..., description="法令名")
    law_num: str = Field(..., description="法令番号")

class LawResponse(BaseModel):
    results: list[LawItem] = Field(..., description="法律情報のリスト")


# ------------------------------
# 実装メソッド
# ------------------------------

@router.get("/wake")
async def wake():
    return {"status": "awake"}



@router.get("/by-promulgation-date", response_model=LawResponse,include_in_schema=False)
def getLawNameByIssueDate(
    promulgation_date: str = Query(
        ...,
        description="公布日（フォーマット: yyyy-mm-dd）"
    )
):
    """
    指定した公布日に合致する法律名と法律番号を法令APIから取得するメソッド。

    - **promulgation_date**: yyyy-mm-dd のフォーマットで指定する公布日  
    - 法令APIは以下のように呼び出される：  
      `https://laws.e-gov.go.jp/api/2/laws?promulgation_date_from=YYYY-MM-DD&promulgation_date_to=YYYY-MM-DD`
    - 取得結果から `revision_info.law_title` と `law_info.law_num` を抽出し辞書型リストで返却する
    """

    # API URL作成
    api_url = (
        "https://laws.e-gov.go.jp/api/2/laws"
        f"?promulgation_date_from={promulgation_date}"
        f"&promulgation_date_to={promulgation_date}"
    )

    # API呼び出し
    response = requests.get(api_url)
    print(api_url)

    # HTTPエラー（400/500 など）
    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"法令API呼び出しエラー: {response.text}"
        )

    data = response.json()

    laws = data.get("laws", [])

    # 件数０件
    if not laws:
        raise HTTPException(
            status_code=404,
            detail="指定した公布日の法律が見つかりませんでした"
        )

    results = []

    # リストをループして辞書型リストを作成
    for item in laws:
        revision = item.get("revision_info", {})
        law_info = item.get("law_info", {})

        law_title = revision.get("law_title")
        law_num = law_info.get("law_num")

        if law_title and law_num:
            results.append(LawItem(law_title=law_title, law_num=law_num))

    return LawResponse(results=results)


@router.get("/by-month-day", response_model=LawResponse,include_in_schema=False)
def getLawNameByMonthDay(
    month_day: str = Query(
        ...,
        description="月日（フォーマット: mm/dd）"
    )
):
    """
    指定した月日（mm/dd）に該当する法律名を取得するメソッド。
    内部で既存の getLawNameByIssueDate を呼び出して結果をまとめます。
    """
    try:
        month, day = map(int, month_day.split("/"))
    except ValueError:
        raise HTTPException(status_code=400, detail="month_dayは mm/dd 形式で指定してください")

    # 年の範囲: 明治元年（1868年）～現在
    start_year = 1868
    end_year = datetime.datetime.now().year

    all_results = []

    for year in range(start_year, end_year + 1):
        date_str = f"{year:04d}-{month:02d}-{day:02d}"
        try:
            resp = getLawNameByIssueDate(promulgation_date=date_str)
            all_results.extend(resp.results)
        except HTTPException:
            # 400/404等は無視して次の年へ
            continue

    if not all_results:
        raise HTTPException(status_code=404, detail="指定した月日に該当する法律が見つかりませんでした")

    return LawResponse(results=all_results)

# ------------------------------
# 月日から法律を取得するエンドポイント
# ------------------------------
@router.get("/by-month-day-parallel", response_model=LawResponse,include_in_schema=False)
async def getLawNameByMonthDay(month_day: str = Query(..., description="月日（フォーマット: mm/dd）")):
    """
    指定した月日（mm/dd）に該当する法律名を取得。
    getLawNameByIssueDate を ThreadPoolExecutor で並列実行します。
    """
    try:
        month, day = map(int, month_day.split("/"))
    except ValueError:
        raise HTTPException(status_code=400, detail="month_dayは mm/dd 形式で指定してください")

    start_year = 1868
    end_year = datetime.datetime.now().year

    all_results = []

    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=50) as executor:
        tasks = []
        for year in range(start_year, end_year + 1):
            date_str = f"{year:04d}-{month:02d}-{day:02d}"
            # run_in_executor で同期関数を並列実行
            tasks.append(loop.run_in_executor(executor, getLawNameByIssueDate, date_str))

        # 並列実行して結果を待つ
        results_nested = await asyncio.gather(*tasks, return_exceptions=True)

    # 結果をまとめる
    for res in results_nested:
        if isinstance(res, Exception):
            continue  # エラーは無視
        all_results.extend(res.results)

    if not all_results:
        raise HTTPException(status_code=404, detail="指定した月日に該当する法律が見つかりませんでした")

    return LawResponse(results=all_results)

@router.get("/by-title", response_model=LawResponse,summary="法令番号取得")
def getLawNumberByTitle(
    law_title: str = Query(..., description="法令名を指定してください（例：国家行政組織法）"),
    exact_match: bool = Query(
        False,
        description="True を指定すると完全一致のもののみ返却します"
    )
):
    """
    法律名から法令番号を取得するメソッド。
    """

    # ------------------------------
    # 1. API URL（URLエンコードしたタイトルを使用）
    # ------------------------------
    encoded_title = quote(law_title)
    api_url = f"https://laws.e-gov.go.jp/api/2/laws?law_title={encoded_title}"

    # ------------------------------
    # 2. API 呼び出し
    # ------------------------------
    response = requests.get(api_url)

    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"法令APIの呼び出しに失敗しました: {response.text}"
        )

    data = response.json()
    laws = data.get("laws", [])

    if not laws:
        raise HTTPException(
            status_code=404,
            detail="法律が1件も見つかりませんでした"
        )

    # ------------------------------
    # 3. 取得結果整形
    # ------------------------------
    results = []
    for item in laws:
        revision = item.get("revision_info", {})
        law_info = item.get("law_info", {})

        title = revision.get("law_title")
        num = law_info.get("law_num")

        if not (title and num):
            continue

        # ★ 完全一致が要求されている場合はフィルタリング
        if exact_match and title != law_title:
            continue

        results.append(LawItem(law_title=title, law_num=num))

    # 完全一致モードで該当ゼロのときは 404
    if exact_match and not results:
        raise HTTPException(
            status_code=404,
            detail="完全一致する法律は見つかりませんでした"
        )

    return LawResponse(results=results)

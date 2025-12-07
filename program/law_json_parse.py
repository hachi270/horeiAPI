import json
import re
import sys
from pydantic import BaseModel
from typing import Optional


class LawUnit(BaseModel):
    part: Optional[str] = None
    article: Optional[str] = None
    article_caption: Optional[str] = None  # ★追加！
    paragraph: Optional[str] = None
    item: Optional[str] = None

    # 細分（会社法のイロハなど）
    sub1: Optional[str] = None
    sub2: Optional[str] = None
    sub3: Optional[str] = None
    sub4: Optional[str] = None

    text: str

    def __repr__(self):
        parts = []

        if self.part:
            parts.append(f"（{self.part}）")

        if self.article:
            parts.append(f"{self.article}")

        # 見出し（ArticleCaption）をタイトルに含めてもよい
        if self.article_caption:
            parts.append(f"{self.article_caption}")

        if self.paragraph:
            parts.append(f"{self.paragraph}項")
        if self.item:
            parts.append(f"{self.item}号")

        if self.sub1:
            parts.append(f"{self.sub1}")
        if self.sub2:
            parts.append(f"{self.sub2}")
        if self.sub3:
            parts.append(f"{self.sub3}")
        if self.sub4:
            parts.append(f"{self.sub4}")

        title = "".join(parts) if parts else "本文"
        return f"{title}: {self.text}"


def parse_law(node, context=None, results=None):
    if results is None:
        results = []

    if context is None:
        context = {
            "part": None,
            "article": None,
            "article_caption": None,  # ★追加！
            "paragraph": None,
            "item": None,
            "sub1": None,
            "sub2": None,
            "sub3": None,
            "sub4": None
        }

    tag = node.get("tag")
    attr = node.get("attr", {})
    children = node.get("children", [])

    # ---- 本則/附則 ----
    if tag == "MainProvision":
        context = context.copy()
        context["part"] = "本則"

    elif tag == "SupplProvision":
        context = context.copy()
        context["part"] = "附則"

    # ---- Article ----
    if tag == "Article":
        context = context.copy()
        context["article"] = attr.get("Num")
        context["article_caption"] = None  # ★見出しを初期化
        context["paragraph"] = None
        context["item"] = None
        context["sub1"] = None
        context["sub2"] = None
        context["sub3"] = None
        context["sub4"] = None
        # 追加：内部 ArticleCaption 探索
        for c in children:
            if isinstance(c, dict) and c.get("tag") == "ArticleCaption":
                context["article_caption"] = "".join(
                    cc for cc in c.get("children", []) if isinstance(cc, str)
                ).strip()


    # ---- Paragraph ----
    if tag == "Paragraph":
        context = context.copy()
        context["paragraph"] = attr.get("Num")
        context["item"] = None
        context["sub1"] = None
        context["sub2"] = None
        context["sub3"] = None
        context["sub4"] = None

    # ---- Item（号） ----
    if tag == "Item":
        context = context.copy()
        context["item"] = attr.get("Num")
        context["sub1"] = None
        context["sub2"] = None
        context["sub3"] = None
        context["sub4"] = None

    # ---- Subitems（号の細分）----
    if tag == "Subitem1":
        context = context.copy()
        context["sub1"] = attr.get("Num")
        context["sub2"] = None
        context["sub3"] = None
        context["sub4"] = None

    if tag == "Subitem2":
        context = context.copy()
        context["sub2"] = attr.get("Num")
        context["sub3"] = None
        context["sub4"] = None

    if tag == "Subitem3":
        context = context.copy()
        context["sub3"] = attr.get("Num")
        context["sub4"] = None

    if tag == "Subitem4":
        context = context.copy()
        context["sub4"] = attr.get("Num")

    # ---- 本文 ----
    if tag == "Sentence":
        for text in children:
            if isinstance(text, str) and text.strip():
                results.append(
                    LawUnit(
                        part=context["part"],
                        article=context["article"],
                        article_caption=context["article_caption"],  # ★追加！
                        paragraph=context["paragraph"],
                        item=context["item"],
                        sub1=context["sub1"],
                        sub2=context["sub2"],
                        sub3=context["sub3"],
                        sub4=context["sub4"],
                        text=text.strip()
                    )
                )

    # ---- 再帰 ----
    for c in children:
        if isinstance(c, dict):
            parse_law(c, context=context, results=results)

    return results


# ============================
#        main 関数
# ============================
def main():
    if len(sys.argv) < 2:
        print("使い方: python parse_law.py <jsonファイル>")
        sys.exit(1)

    json_path = sys.argv[1]

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    law_tree = data.get("law_full_text") or data

    results = parse_law(law_tree)

    for r in results:
        print(r)


if __name__ == "__main__":
    main()

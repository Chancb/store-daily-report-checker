
import pandas as pd


def check_daily_reports(df, store_df):
    """
    日報データを確認し、エラー一覧を返す関数
    """

    errors = []

    def is_blank(value):
        return pd.isna(value) or str(value).strip() == ""

    # 数値を安全に比較するための関数
    def to_number(value):
        if pd.isna(value):
            return 0
        return float(value)

    # ① 店舗ごとの日報を確認
    for _, row in df.iterrows():

        store = row["店舗名"]

        
        # ② つり銭準備金の確認
        standard_amount = 150000
        actual_amount = to_number(row["当日つり銭準備金(円)"])

        if actual_amount != standard_amount:
            difference = standard_amount - actual_amount

            errors.append({
                "店舗名": store,
                "エラー内容": "つり銭準備金不一致",
                "詳細": (
                    f"基準額：{standard_amount:,.0f}円、"
                    f"現在の金額：{actual_amount:,.0f}円、"
                    f"差額：{difference:,.0f}円"
                )
            })


        # ③ 過不足の確認
        if to_number(row["過不足(円)"]) != 0:
            errors.append({
                "店舗名": store,
                "エラー内容": "過不足あり",
                "詳細": f"過不足：{to_number(row['過不足(円)']):,.0f}円"
        })

        # ④ 検算差額の確認
        if to_number(row["検算差額(円)"]) != 0:
            errors.append({
                "店舗名": store,
                "エラー内容": "検算差額あり",
                "詳細": f"検算差額：{to_number(row['検算差額(円)']):,.0f}円"
        })

        # ⑤ キャッシュカウントの確認
        if (
            not is_blank(row["キャッシュカウント回数"])
            and to_number(row["キャッシュカウント回数"]) > 0
        ):
            if (
                is_blank(row["キャッシュカウント時刻"])
                or is_blank(row["キャッシュカウント担当者"])
            ):
                errors.append({
                    "店舗名": store,
                    "エラー内容": "キャッシュカウント入力漏れ",
                    "詳細": "時刻または担当者が未入力です"
                })

        # ⑥ 取引取消の確認
        if to_number(row["取引取消回数"]) > 0:
            required_fields = [
                "元取引番号",
                "修正番号",
                "修正後番号",
                "取消理由"
            ]

            missing = [
                field for field in required_fields
                if is_blank(row[field])
            ]

            if missing:
                errors.append({
                    "店舗名": store,
                    "エラー内容": "取消詳細入力漏れ",
                    "詳細": "未入力：" + "、".join(missing)
                })

               # ⑦ 品券金額の確認
        ticket_total = (
            to_number(row["品券_商品券(円)"])
            + to_number(row["品券_地域商品券(円)"])
        )

        accounting_ticket = to_number(row["会計_品券(円)"])

        if ticket_total != accounting_ticket:
            errors.append({
                "店舗名": store,
                "エラー内容": "品券金額不一致",
                "詳細": (
                    f"会計情報：{accounting_ticket:,.0f}円、"
                    f"内訳合計：{ticket_total:,.0f}円"
                )
            })

                # ⑧ 売掛情報の確認
        accounts_receivable = to_number(row["会計_売掛(円)"])
        receivable_detail = to_number(row["売掛_金額(円)"])

        if accounts_receivable > 0:
            if (
                accounts_receivable != receivable_detail
                or is_blank(row["売掛_顧客名"])
                or is_blank(row["売掛_備考"])
            ):
                customer_name = (
                    "未入力"
                    if is_blank(row["売掛_顧客名"])
                    else str(row["売掛_顧客名"]).strip()
                )

                receivable_note = (
                    "未入力"
                    if is_blank(row["売掛_備考"])
                    else str(row["売掛_備考"]).strip()
                )

                difference = accounts_receivable - receivable_detail

                errors.append({
                    "店舗名": store,
                    "エラー内容": "売掛情報入力漏れ・金額不一致",
                    "詳細": (
                        f"売掛金額：{accounts_receivable:,.0f}円、"
                        f"内訳合計：{receivable_detail:,.0f}円、"
                        f"差額：{difference:,.0f}円、"
                        f"顧客名：{customer_name}、"
                        f"備考：{receivable_note}"
                    )
                })
    # ⑨ 日報未提出の店舗を確認
    submitted_stores = set(df["店舗名"].dropna())
    all_stores = set(store_df["店舗名"].dropna())

    for store in sorted(all_stores - submitted_stores):
        errors.append({
            "店舗名": store,
            "エラー内容": "日報未提出",
            "詳細": "対象日の日報が提出されていません"
        })

    return pd.DataFrame(errors)

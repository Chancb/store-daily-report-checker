
import io
import json
import re
import requests
from pathlib import Path

import streamlit as st
import pandas as pd
from checker import check_daily_reports


# =====================================
# Dify AI接続機能
# =====================================

def generate_ai_message(store_name, error_details, target_date):
    """Difyに店舗名・日付・エラー内容を送り、修正依頼文を取得する"""

    api_key = st.secrets["DIFY_API_KEY"]

    url = "https://api.dify.ai/v1/chat-messages"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "inputs": {
            "store_name": store_name,
            "error_details": error_details,
            "target_date": target_date
        },
        "query": "店舗への修正依頼文を作成してください。",
        "response_mode": "blocking",
        "user": "daily-report-app"
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=60
    )

    if not response.ok:
        raise Exception(
            f"ステータスコード：{response.status_code}\n"
            f"Difyからの回答：{response.text}"
        )

    result = response.json()

    return result["answer"]


# =====================================
# AIが使えない場合の定型文作成機能
# =====================================

def generate_fallback_message(store_name, error_details, target_date):
    """Difyが利用できない場合に、Pythonで修正依頼文を作成する"""

    return (
        f"{store_name} 店舗責任者様\n\n"
        "お疲れさまです。\n"
        f"{target_date}の日報について、以下の確認事項がありました。\n\n"
        "【確認・修正をお願いしたい内容】\n"
        f"{error_details}\n\n"
        "お手数ですが、内容をご確認のうえ、必要な修正をお願いいたします。\n"
        "修正が完了しましたら、ご連絡をお願いいたします。\n\n"
        "よろしくお願いいたします。"
    )


# =====================================
# エラー内容を店舗向けの文章に変換
# =====================================

def format_error_for_message(row):
    """エラー一覧を店舗向けの読みやすい文章に変換する"""

    error_type = str(row.get("エラー内容", "")).strip()
    detail = str(row.get("詳細", "")).strip()

    def formatted_amount(text):

        match = re.search(
            r"-?[0-9][0-9,]*(?:\.[0-9]+)?",
            text
        )

        if not match:
            return None

        value = float(
            match.group(0).replace(",", "")
        )

        if value.is_integer():
            return f"{int(value):,}円"

        return f"{value:,.2f}円"

    # ① つり銭準備金
    if "つり銭準備金" in error_type:
        return f"・つり銭準備金が基準額と一致していません。{detail}"

    # ② 過不足
    if "過不足" in error_type:

        amount = formatted_amount(detail)

        if amount:
            return (
                f"・レジの過不足が発生しています（{amount}）。"
                "金額をご確認ください。"
            )

        return f"・レジの過不足が発生しています。{detail}"

    # ③ 検算差額
    if "検算差額" in error_type:

        amount = formatted_amount(detail)

        if amount:
            return (
                f"・レジの検算差額が発生しています（{amount}）。"
                "計算内容をご確認ください。"
            )

        return f"・レジの検算差額が発生しています。{detail}"

    # ④ キャッシュカウント
    if "キャッシュカウント" in error_type:
        return f"・キャッシュカウントの入力内容が不足しています。{detail}"

    # ⑤ 取引取消
    if "取消" in error_type:
        return f"・取引取消の詳細情報が不足しています。{detail}"

    # ⑥ 品券
    if "品券" in error_type:
        return f"・品券の金額が一致していません。{detail}"

    # ⑦ 売掛
    if "売掛" in error_type:
        return (
            "・売掛情報に入力漏れ、または金額の不一致があります。\n"
            f"  {detail}"
        )

    # ⑧ 日報未提出
    if "未提出" in error_type:
        return "・日報が提出されていません。日報の提出状況をご確認ください。"

    # その他のエラー
    if detail:
        return f"・{error_type}：{detail}"

    return f"・{error_type}"


# =====================================
# ページ設定
# =====================================

st.set_page_config(
    page_title="店舗日報管理システム",
    page_icon="📊",
    layout="wide"
)


# =====================================
# 保存ファイル
# =====================================

STATUS_FILE = Path(__file__).parent / "store_status.json"


# =====================================
# 保存済みの対応状況を読み込む
# =====================================

if "store_status" not in st.session_state:

    if STATUS_FILE.exists():

        try:

            with STATUS_FILE.open("r", encoding="utf-8") as f:
                st.session_state["store_status"] = json.load(f)

        except (json.JSONDecodeError, OSError):
            st.session_state["store_status"] = {}

    else:
        st.session_state["store_status"] = {}


# =====================================
# デザイン設定
# =====================================

st.markdown("""
<style>
    .stApp {
        background-color: #F5F7FB;
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1400px;
    }

    h1 {
        color: #183153;
        font-weight: 750;
        letter-spacing: 0.02em;
    }

    h2, h3 {
        color: #24476B;
        font-weight: 650;
    }

    [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E1E8F0;
        padding: 20px;
        border-radius: 14px;
        box-shadow: 0 3px 10px rgba(20, 40, 70, 0.05);
    }

    [data-testid="stMetricLabel"] {
        color: #64748B;
        font-weight: 600;
    }

    [data-testid="stMetricValue"] {
        color: #183153;
        font-weight: 750;
    }

    [data-testid="stDataFrame"] {
        background-color: #FFFFFF;
        border: 1px solid #E5EAF1;
        border-radius: 12px;
        padding: 4px;
    }

    .stButton > button,
    .stDownloadButton > button {
        border-radius: 9px;
        font-weight: 600;
        padding: 0.55rem 1rem;
        transition: all 0.2s ease;
    }

    .stTabs [data-baseweb="tab"] {
        font-weight: 600;
        color: #52657A;
        padding-left: 20px;
        padding-right: 20px;
    }

    .stTabs [aria-selected="true"] {
        color: #183153;
    }

    div[data-baseweb="select"] > div {
        border-radius: 8px;
    }

    div[data-baseweb="input"] > div {
        border-radius: 8px;
    }

    hr {
        border-color: #E1E8F0;
    }
</style>
""", unsafe_allow_html=True)


# =====================================
# タイトル
# =====================================

st.title("📊 店舗日報管理システム")

st.caption("DAILY REPORT MANAGEMENT SYSTEM")

st.markdown("""
日報の提出状況・入力エラー・店舗への対応状況を一元管理する業務支援システムです。

Excelデータを読み込み、入力内容の自動チェックから、
店舗への修正依頼文の作成、対応状況の管理までをサポートします。
""")

st.divider()


# =====================================
# Excelアップロード
# =====================================

st.subheader("📁 日報データの読み込み")

st.info(
    "日報Excelファイルをアップロードすると、"
    "全店舗の提出状況と入力エラーを自動でチェックします。"
)

uploaded_file = st.file_uploader(
    "チェックする日報Excelファイルを選択してください",
    type=["xlsx"],
    help="Excel形式（.xlsx）のファイルに対応しています。"
)


if uploaded_file is not None:

    # =================================
    # Excel読み込み
    # =================================

    df = pd.read_excel(
        uploaded_file,
        sheet_name="日報データ"
    )

    # 日報の対象日を取得
    date_values = df["日付"].dropna()

    if not date_values.empty:

        target_date_value = pd.to_datetime(
            date_values.iloc[0]
        )

        target_date = (
            f"{target_date_value.month}月"
            f"{target_date_value.day}日"
        )

    else:
        target_date = "対象日不明"

    store_df = pd.read_excel(
        uploaded_file,
        sheet_name="店舗一覧"
    )


    # =================================
    # エラー検出
    # =================================

    error_df = check_daily_reports(df, store_df)


    # =================================
    # 集計
    # =================================

    total_stores = len(store_df)

    submitted_stores = df["店舗名"].nunique()

    missing_stores = total_stores - submitted_stores

    error_count = len(error_df)


    # =================================
    # 全店舗のエラー件数を集計
    # =================================

    store_rows = []

    for store in store_df["店舗名"].dropna():

        count = len(
            error_df[error_df["店舗名"] == store]
        )

        if count == 0:
            status = "エラーなし"

        else:
            status = st.session_state["store_status"].get(
                store, "未対応"
            )

        store_rows.append({
            "店舗名": store,
            "エラー件数": count,
            "対応状況": status
        })

    status_df = pd.DataFrame(store_rows)


    # =================================
    # 対応状況別の店舗数を集計
    # =================================

    status_counts = (
        status_df["対応状況"]
        .value_counts()
        .reindex(
            ["未対応", "連絡済み", "返信あり", "修正完了"],
            fill_value=0
        )
    )


    # =================================
    # 店舗への連絡完了を保存する処理
    # =================================

    def mark_store_contacted(store):

        st.session_state["store_status"][store] = "連絡済み"

        st.session_state[f"status_{store}"] = "連絡済み"

        with STATUS_FILE.open("w", encoding="utf-8") as f:

            json.dump(
                st.session_state["store_status"],
                f,
                ensure_ascii=False,
                indent=2
            )

        st.session_state["contact_saved_store"] = store


    # =================================
    # 店舗からの返信を保存する処理
    # =================================

    def mark_store_replied(store):

        st.session_state["store_status"][store] = "返信あり"

        st.session_state[f"status_{store}"] = "返信あり"

        with STATUS_FILE.open("w", encoding="utf-8") as f:

            json.dump(
                st.session_state["store_status"],
                f,
                ensure_ascii=False,
                indent=2
            )

        st.session_state["replied_saved_store"] = store


    # =================================
    # 店舗の修正完了を保存する処理
    # =================================

    def mark_store_completed(store):

        st.session_state["store_status"][store] = "修正完了"

        st.session_state[f"status_{store}"] = "修正完了"

        with STATUS_FILE.open("w", encoding="utf-8") as f:

            json.dump(
                st.session_state["store_status"],
                f,
                ensure_ascii=False,
                indent=2
            )

        st.session_state["completed_saved_store"] = store


    # =================================
    # タブ作成
    # =================================

    tab1, tab2, tab3 = st.tabs([
        "📈 ダッシュボード",
        "🏪 店舗管理",
        "📥 データ・出力"
    ])


    # =================================
    # 対応状況ごとに色を設定
    # =================================

    def color_status(value):

        if value == "未対応":
            return "background-color: #FDE8E8; color: #B42318"

        elif value == "連絡済み":
            return "background-color: #E6F0FF; color: #175CD3"

        elif value == "返信あり":
            return "background-color: #FFF4CC; color: #946200"

        elif value == "修正完了":
            return "background-color: #DCFCE7; color: #15803D"

        elif value == "エラーなし":
            return "background-color: #F1F5F9; color: #475569"

        return ""


    # =================================
    # タブ1：ダッシュボード
    # =================================

    with tab1:

        st.subheader("📊 日報チェック状況")

        st.caption("アップロードされた日報データの集計結果")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "対象店舗",
            f"{total_stores}店舗",
            help="今回のチェック対象となる全店舗数"
        )

        col2.metric(
            "提出済み",
            f"{submitted_stores}店舗",
            help="日報を提出した店舗数"
        )

        col3.metric(
            "エラー件数",
            f"{error_count}件",
            help="検出された入力エラーの合計"
        )

        col4.metric(
            "未提出",
            f"{missing_stores}店舗",
            help="日報が提出されていない店舗数"
        )

        st.divider()

        st.subheader("📋 店舗への対応状況")

        st.caption(
            "エラーが検出された店舗への連絡・修正対応の進捗"
        )

        status_col1, status_col2, status_col3, status_col4 = st.columns(4)

        status_col1.metric(
            "未対応",
            f"{status_counts['未対応']}店舗"
        )

        status_col2.metric(
            "連絡済み",
            f"{status_counts['連絡済み']}店舗"
        )

        status_col3.metric(
            "返信あり",
            f"{status_counts['返信あり']}店舗"
        )

        status_col4.metric(
            "修正完了",
            f"{status_counts['修正完了']}店舗"
        )


        # =================================
        # 未対応店舗の確認
        # =================================

        st.divider()

        st.subheader("⚠️ 未対応店舗")

        unresolved_stores = status_df[
            status_df["対応状況"] == "未対応"
        ]

        if not unresolved_stores.empty:

            st.warning(
                f"現在、{len(unresolved_stores)}店舗が未対応です。"
            )

            st.dataframe(
                unresolved_stores[["店舗名", "エラー件数"]],
                use_container_width=True,
                hide_index=True
            )

        else:

            st.success("未対応の店舗はありません！")


        # =================================
        # 修正完了店舗の確認
        # =================================

        st.divider()

        st.subheader("✅ 修正完了店舗")

        completed_stores = status_df[
            status_df["対応状況"] == "修正完了"
        ]

        if not completed_stores.empty:

            st.success(
                f"{len(completed_stores)}店舗の修正が完了しています。"
            )

            st.dataframe(
                completed_stores[["店舗名", "エラー件数"]],
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info("修正完了した店舗はまだありません。")


        # =================================
        # 店舗別エラー件数
        # =================================

        st.divider()

        st.subheader("🏪 店舗別エラー件数")

        store_error_df = status_df[
            ["店舗名", "エラー件数"]
        ].sort_values(
            "エラー件数",
            ascending=False
        )

        st.dataframe(
            store_error_df,
            use_container_width=True,
            hide_index=True
        )


        # =================================
        # 全店舗の対応状況
        # =================================

        st.divider()

        st.subheader("📋 全店舗の対応状況")

        styled_status_df = status_df.style.map(
            color_status,
            subset=["対応状況"]
        )

        st.dataframe(
            styled_status_df,
            use_container_width=True,
            hide_index=True
        )


    # =================================
    # タブ2：店舗管理
    # =================================

    with tab2:

        st.subheader("🔎 店舗別エラー・対応状況")

        store_list = store_df["店舗名"].dropna().tolist()

        selected_store = st.selectbox(
            "確認する店舗を選択してください",
            store_list
        )

        selected_errors = error_df[
            error_df["店舗名"] == selected_store
        ]

        store_error_count = len(selected_errors)

        st.divider()

        st.write(f"### {selected_store}")


        # ---------------------------------
        # エラーがある場合
        # ---------------------------------

        if store_error_count > 0:

            st.warning(
                f"確認が必要なエラー：{store_error_count}件"
            )

            st.dataframe(
                selected_errors,
                use_container_width=True,
                hide_index=True
            )

            st.divider()


            # =================================
            # AI・定型文による修正依頼文作成機能
            # =================================

            st.subheader("🤖 修正依頼文の作成")

            st.write(
                "まずDify AIで文章を作成します。AIが利用できない場合は、"
                "Pythonが定型文を自動作成します。"
            )

            ai_text_key = f"ai_message_{selected_store}"

            if st.button(
                "✨ 修正依頼文を作成（AI優先）",
                key=f"generate_ai_{selected_store}"
            ):

                # Dify AIに渡す元のエラー情報
                error_details = "\n".join(
                    selected_errors.astype(str).apply(
                        lambda row: "・" + " / ".join(row),
                        axis=1
                    ).tolist()
                )

                # Pythonの定型文に使う読みやすいエラー情報
                fallback_error_details = "\n".join(
                    selected_errors.apply(
                        format_error_for_message,
                        axis=1
                    ).tolist()
                )

                try:

                    with st.spinner(
                        "Dify AIが修正依頼文を作成しています..."
                    ):

                        message = generate_ai_message(
                            selected_store,
                            error_details,
                            target_date
                        )

                    st.session_state[ai_text_key] = message

                    st.success("AI修正依頼文を作成しました！")

                except Exception as e:

                    fallback_message = generate_fallback_message(
                        selected_store,
                        fallback_error_details,
                        target_date
                    )

                    st.session_state[ai_text_key] = fallback_message

                    st.warning(
                        "Dify AIを利用できなかったため、"
                        "代わりに定型文で修正依頼文を作成しました。"
                    )

                    with st.expander("AIが利用できなかった理由"):
                        st.code(str(e))


            # =================================
            # 作成した文章の表示・編集
            # =================================

            if ai_text_key in st.session_state:

                st.text_area(
                    "修正依頼文（AI生成または定型文・編集できます）",
                    key=ai_text_key,
                    height=220
                )

                st.caption(
                    "内容を確認・編集してから、店舗への連絡に使用してください。"
                )

                st.write("📋 コピー用の修正依頼文")

                st.code(
                    st.session_state[ai_text_key],
                    language=None
                )

                st.divider()

                st.caption(
                    "店舗への連絡・返信・修正の進捗に応じて、下のボタンを押してください。"
                )


                # =================================
                # 連絡済みボタン
                # =================================

                st.button(
                    "✓ 連絡済みに変更",
                    key=f"contacted_{selected_store}",
                    on_click=mark_store_contacted,
                    args=(selected_store,)
                )

                if st.session_state.get("contact_saved_store") == selected_store:

                    st.success(
                        f"{selected_store}の対応状況を「連絡済み」に変更しました！"
                    )


                # =================================
                # 返信ありボタン
                # =================================

                st.button(
                    "↩ 返信ありに変更",
                    key=f"replied_{selected_store}",
                    on_click=mark_store_replied,
                    args=(selected_store,)
                )

                if st.session_state.get("replied_saved_store") == selected_store:

                    st.success(
                        f"{selected_store}の対応状況を「返信あり」に変更しました！"
                    )


                # =================================
                # 修正完了ボタン
                # =================================

                st.button(
                    "✓ 修正完了に変更",
                    key=f"completed_{selected_store}",
                    on_click=mark_store_completed,
                    args=(selected_store,)
                )

                if st.session_state.get("completed_saved_store") == selected_store:

                    st.success(
                        f"{selected_store}の対応状況を「修正完了」に変更しました！"
                    )


            st.divider()


            # =================================
            # 対応状況の管理
            # =================================

            st.subheader("📋 対応状況の管理")

            st.caption(
                "店舗への連絡・返信・修正の進捗を選択してください。"
                "変更後は「対応状況を保存」を押すと記録されます。"
            )

            status_options = [
                "未対応",
                "連絡済み",
                "返信あり",
                "修正完了"
            ]

            current_status = st.session_state[
                "store_status"
            ].get(selected_store, "未対応")

            if current_status not in status_options:
                current_status = "未対応"

            selected_status = st.selectbox(
                "現在の対応状況",
                status_options,
                index=status_options.index(current_status),
                key=f"status_{selected_store}"
            )


            # =================================
            # 対応状況を保存するボタン
            # =================================

            if st.button(
                "💾 対応状況を保存",
                key=f"save_status_{selected_store}"
            ):

                st.session_state["store_status"][
                    selected_store
                ] = selected_status

                with STATUS_FILE.open("w", encoding="utf-8") as f:

                    json.dump(
                        st.session_state["store_status"],
                        f,
                        ensure_ascii=False,
                        indent=2
                    )

                st.success(
                    f"{selected_store}の対応状況を「{selected_status}」に保存しました！"
                )


        else:

            st.success(
                "この店舗に確認が必要なエラーはありません。"
            )


        # =================================
        # 全店舗の対応状況一覧
        # =================================

        st.divider()

        st.subheader("📊 全店舗の対応状況一覧")

        for index, row in status_df.iterrows():

            store = row["店舗名"]

            if row["エラー件数"] > 0:

                status_df.at[index, "対応状況"] = (
                    st.session_state["store_status"].get(
                        store, "未対応"
                    )
                )

        styled_store_status_df = status_df.style.map(
            color_status,
            subset=["対応状況"]
        )

        st.dataframe(
            styled_store_status_df,
            use_container_width=True,
            hide_index=True
        )


    # =================================
    # タブ3：データ・出力
    # =================================

    with tab3:

        st.subheader("🚨 エラー一覧")

        if not error_df.empty:

            st.dataframe(
                error_df,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.success("エラーはありません！")


        st.divider()

        st.subheader("📥 チェック結果のダウンロード")


        # =================================
        # Excelファイル作成
        # =================================

        output = io.BytesIO()

        with pd.ExcelWriter(
            output,
            engine="openpyxl"
        ) as writer:

            # 集計情報を作成
            summary_df = pd.DataFrame([
                ["対象店舗", f"{total_stores}店舗"],
                ["提出済み", f"{submitted_stores}店舗"],
                ["未提出", f"{missing_stores}店舗"],
                ["エラー件数", f"{error_count}件"],
                ["未対応", f"{status_counts['未対応']}店舗"],
                ["連絡済み", f"{status_counts['連絡済み']}店舗"],
                ["返信あり", f"{status_counts['返信あり']}店舗"],
                ["修正完了", f"{status_counts['修正完了']}店舗"]
            ], columns=["集計項目", "件数"])


            # =================================
            # 店舗別対応状況シート
            # =================================

            summary_df.to_excel(
                writer,
                sheet_name="店舗別対応状況",
                index=False
            )

            status_df.to_excel(
                writer,
                sheet_name="店舗別対応状況",
                index=False,
                startrow=11
            )


            # =================================
            # エラー一覧シート
            # =================================

            error_df.to_excel(
                writer,
                sheet_name="エラー一覧",
                index=False
            )


            # =================================
            # 日報データシート
            # =================================

            df.to_excel(
                writer,
                sheet_name="日報データ",
                index=False
            )


            # =================================
            # Excelの見た目を整える
            # =================================

            from openpyxl.styles import Font, PatternFill, Alignment

            for sheet_name in writer.sheets:

                worksheet = writer.sheets[sheet_name]

                # 列幅を自動調整
                for column_cells in worksheet.columns:

                    max_length = 0

                    column_letter = column_cells[0].column_letter

                    for cell in column_cells:

                        if cell.value is not None:

                            max_length = max(
                                max_length,
                                len(str(cell.value))
                            )

                    worksheet.column_dimensions[
                        column_letter
                    ].width = min(max_length + 4, 40)


                # 1行目の見出しを装飾
                for cell in worksheet[1]:

                    cell.font = Font(
                        bold=True,
                        color="FFFFFF"
                    )

                    cell.fill = PatternFill(
                        fill_type="solid",
                        fgColor="2F5597"
                    )

                    cell.alignment = Alignment(
                        horizontal="center"
                    )


            # 店舗別対応状況シートの店舗一覧の見出しも装飾
            worksheet = writer.sheets["店舗別対応状況"]

            for cell in worksheet[12]:

                cell.font = Font(
                    bold=True,
                    color="FFFFFF"
                )

                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor="2F5597"
                )

                cell.alignment = Alignment(
                    horizontal="center"
                )


        # =================================
        # Excelダウンロードボタン
        # =================================

        st.download_button(
            label="📥 チェック結果をExcelでダウンロード",
            data=output.getvalue(),
            file_name="日報チェック結果.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )


        st.divider()

        st.subheader("📂 元データの確認")

        with st.expander("元の日報データを確認する"):

            st.dataframe(
                df,
                use_container_width=True
            )

        with st.expander("店舗一覧を確認する"):

            st.dataframe(
                store_df,
                use_container_width=True
            )


else:

    st.info(
        "まずは日報Excelファイルをアップロードしてください。"
    )

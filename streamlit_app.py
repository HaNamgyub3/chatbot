import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timedelta

# Set page layout to wide
st.set_page_config(
    page_title="📈 주식 정보 대시보드 (Stock Information Dashboard)",
    page_icon="📈",
    layout="wide",
)

# App Title & Description
st.title("📈 주식 정보 대시보드 (Stock Dashboard)")
st.write(
    "실시간 주가 조회, 기업 재무 지표, 상호작용형 차트 및 최신 뉴스 등을 제공하는 올인원 주식 정보 대시보드입니다."
)

# --- SIDEBAR: Controls ---
st.sidebar.header("🔍 검색 및 설정")

# Input for stock ticker (with defaults)
ticker_input = st.sidebar.text_input(
    "주식 티커 입력 (Ticker Symbol)",
    value="AAPL",
    help="예: 애플(AAPL), 테슬라(TSLA), 삼성전자(005930.KS), 엔비디아(NVDA)",
).strip().upper()

# Date range selection
st.sidebar.subheader("📅 조회 기간 설정")
today = datetime.today()
default_start = today - timedelta(days=365)

start_date = st.sidebar.date_input("시작일 (Start Date)", default_start)
end_date = st.sidebar.date_input("종료일 (End Date)", today)

# Ensure start date is before end date
if start_date > end_date:
    st.sidebar.error("시작일은 종료일보다 이전이어야 합니다.")

# Fast period selection override
st.sidebar.subheader("⚡ 빠른 선택")
period_options = {
    "직접 선택": None,
    "1주일 (1w)": "7d",
    "1개월 (1m)": "30d",
    "3개월 (3m)": "90d",
    "6개월 (6m)": "180d",
    "1년 (1y)": "365d",
    "3년 (3y)": "1095d",
    "5년 (5y)": "1825d",
}
selected_period = st.sidebar.selectbox("기간 지정", list(period_options.keys()))

if period_options[selected_period] is not None:
    days = int(period_options[selected_period].replace("d", ""))
    start_date = today - timedelta(days=days)
    end_date = today

# --- DATA FETCHING ---
# We use st.cache_resource instead of st.cache_data for yf.Ticker object because it contains unpickleable thread locks
@st.cache_resource(ttl=600)
def get_stock_ticker(ticker):
    try:
        return yf.Ticker(ticker)
    except Exception as e:
        return None

if ticker_input:
    with st.spinner(f"'{ticker_input}' 데이터를 가져오는 중..."):
        stock = get_stock_ticker(ticker_input)

        # Verify ticker validity by trying to fetch history or info
        try:
            # Try a quick history fetch to see if it exists
            hist_check = stock.history(period="1d")
            ticker_exists = not hist_check.empty
        except Exception:
            ticker_exists = False

        if ticker_exists:
            info = stock.info

            # 1. Basic Info Header
            long_name = info.get("longName", ticker_input)
            short_name = info.get("shortName", "")
            company_name = long_name if long_name else (short_name if short_name else ticker_input)

            currency = info.get("currency", "USD")
            sector = info.get("sector", "정보 없음 (N/A)")
            industry = info.get("industry", "정보 없음 (N/A)")
            website = info.get("website", "")
            summary = info.get("longBusinessSummary", "상세 기업 설명이 등록되어 있지 않습니다.")

            st.subheader(f"🏢 {company_name} ({ticker_input})")

            # Grid for Sector, Industry, Website
            col_info1, col_info2, col_info3 = st.columns(3)
            with col_info1:
                st.markdown(f"**섹터 (Sector):** {sector}")
            with col_info2:
                st.markdown(f"**산업 (Industry):** {industry}")
            with col_info3:
                if website:
                    st.markdown(f"**웹사이트:** [{website}]({website})")
                else:
                    st.markdown("**웹사이트:** 정보 없음")

            # 2. Main Metrics (Current Price, Change)
            # Fetch historical data for chart and metrics
            hist = stock.history(start=start_date, end=end_date + timedelta(days=1))

            if not hist.empty:
                current_price = hist['Close'].iloc[-1]

                # Calculate change compared to previous close
                if len(hist) >= 2:
                    prev_close = hist['Close'].iloc[-2]
                else:
                    prev_close = info.get("previousClose", current_price)

                price_change = current_price - prev_close
                price_change_pct = (price_change / prev_close) * 100

                # Formatted Metrics Row
                col_m1, col_m2, col_m3, col_m4 = st.columns(4)

                with col_m1:
                    st.metric(
                        label="현재가 (Current Price)",
                        value=f"{current_price:,.2f} {currency}",
                        delta=f"{price_change:+,.2f} ({price_change_pct:+.2f}%)"
                    )
                with col_m2:
                    day_high = hist['High'].iloc[-1]
                    day_low = hist['Low'].iloc[-1]
                    st.metric(
                        label="당일 고가 / 저가",
                        value=f"{day_high:,.2f} / {day_low:,.2f}",
                        help="오늘 하루 동안 거래된 주가의 최고 및 최저치입니다."
                    )
                with col_m3:
                    volume = hist['Volume'].iloc[-1]
                    st.metric(
                        label="거래량 (Volume)",
                        value=f"{volume:,}",
                    )
                with col_m4:
                    fifty_two_week_high = info.get("fiftyTwoWeekHigh", "정보 없음")
                    fifty_two_week_low = info.get("fiftyTwoWeekLow", "정보 없음")
                    if isinstance(fifty_two_week_high, (int, float)) and isinstance(fifty_two_week_low, (int, float)):
                        val = f"{fifty_two_week_high:,.2f} / {fifty_two_week_low:,.2f}"
                    else:
                        val = f"{fifty_two_week_high} / {fifty_two_week_low}"
                    st.metric(
                        label="52주 최고 / 최저",
                        value=val
                    )

                # --- 3. Interactive Chart ---
                st.markdown("### 📊 주가 분석 차트 (Interactive Chart)")
                chart_type = st.radio("차트 종류", ["캔들스틱 차트 (Candlestick)", "라인 차트 (Line)"], horizontal=True)

                fig = go.Figure()
                if chart_type == "캔들스틱 차트 (Candlestick)":
                    fig.add_trace(go.Candlestick(
                        x=hist.index,
                        open=hist['Open'],
                        high=hist['High'],
                        low=hist['Low'],
                        close=hist['Close'],
                        name="주가 (Price)"
                    ))
                else:
                    fig.add_trace(go.Scatter(
                        x=hist.index,
                        y=hist['Close'],
                        mode='lines',
                        name="종가 (Close Price)",
                        line=dict(color='#00CC96', width=2)
                    ))

                # Style the chart
                fig.update_layout(
                    title=f"{company_name} 주가 추이",
                    yaxis_title=f"주가 ({currency})",
                    xaxis_title="날짜 (Date)",
                    template="plotly_dark",
                    height=500,
                    xaxis_rangeslider_visible=False
                )
                st.plotly_chart(fig, use_container_width=True)

                # --- 4. Tabs for Key Details ---
                tab1, tab2, tab3, tab4 = st.tabs(["📊 주요 재무 지표", "📋 역사적 데이터 (Table)", "📰 최근 뉴스", "🏢 기업 개요"])

                with tab1:
                    st.markdown("#### 🔑 핵심 재무 지표")
                    col_fin1, col_fin2, col_fin3 = st.columns(3)

                    # Convert market cap to a readable format (Trillions, Billions, etc.)
                    market_cap = info.get("marketCap", None)
                    if market_cap:
                        if market_cap >= 1e12:
                            market_cap_str = f"{market_cap / 1e12:.2f}조" if currency == "KRW" else f"${market_cap / 1e12:.2f} T"
                        elif market_cap >= 1e8 and currency == "KRW":
                            market_cap_str = f"{market_cap / 1e8:.0f}억"
                        else:
                            market_cap_str = f"${market_cap / 1e9:.2f} B"
                    else:
                        market_cap_str = "정보 없음"

                    # Calculate dividend yield percentage string
                    div_yield = info.get("dividendYield")
                    if div_yield is not None:
                        dividend_yield_str = f"{div_yield * 100:.2f}%"
                    else:
                        dividend_yield_str = "정보 없음"

                    # Format target mean price
                    target_price = info.get("targetMeanPrice")
                    if target_price is not None:
                        target_price_str = f"{target_price:,.2f} {currency}"
                    else:
                        target_price_str = "정보 없음"

                    # Format total revenue
                    tot_rev = info.get("totalRevenue")
                    if tot_rev is not None:
                        total_revenue_str = f"{tot_rev / 1e9:.2f} B"
                    else:
                        total_revenue_str = "정보 없음"

                    # Format net income
                    net_inc = info.get("netIncomeToCommon")
                    if net_inc is not None:
                        net_income_str = f"{net_inc / 1e9:.2f} B"
                    else:
                        net_income_str = "정보 없음"

                    with col_fin1:
                        st.write(f"**시가총액 (Market Cap):** {market_cap_str}")
                        st.write(f"**PER (Trailing P/E):** {info.get('trailingPE', '정보 없음')}")
                        st.write(f"**PBR (Price to Book):** {info.get('priceToBook', '정보 없음')}")

                    with col_fin2:
                        st.write(f"**배당률 (Dividend Yield):** {dividend_yield_str}")
                        st.write(f"**주당순이익 (EPS):** {info.get('trailingEps', '정보 없음')}")
                        st.write(f"**목표 주가 (Target Mean Price):** {target_price_str}")

                    with col_fin3:
                        st.write(f"**베타 계수 (Beta - 5Y Monthly):** {info.get('beta', '정보 없음')}")
                        st.write(f"**매출액 (Total Revenue):** {total_revenue_str}")
                        st.write(f"**순이익 (Net Income):** {net_income_str}")

                with tab2:
                    st.markdown("#### 📋 역사적 주가 데이터")
                    # Clean index to string format for display
                    hist_display = hist.copy()
                    hist_display.index = hist_display.index.strftime('%Y-%m-%d')
                    st.dataframe(hist_display[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index(ascending=False), use_container_width=True)

                    # CSV Download Option
                    csv = hist_display.to_csv().encode('utf-8')
                    st.download_button(
                        label="📥 CSV 파일로 다운로드",
                        data=csv,
                        file_name=f"{ticker_input}_historical_data.csv",
                        mime="text/csv",
                    )

                with tab3:
                    st.markdown("#### 📰 관련 최신 뉴스")
                    news_list = stock.news
                    if news_list:
                        for item in news_list[:6]:  # Show top 6 news
                            title = item.get("title", "No Title")
                            publisher = item.get("publisher", "No Publisher")
                            link = item.get("link", "#")

                            # Safely fetch provider/publisher from structured schema
                            if isinstance(item.get("content"), dict):
                                content = item["content"]
                                title = content.get("title", title)
                                link = content.get("clickThroughUrl", {}).get("url") or content.get("canonicalUrl", {}).get("url") or link
                                if content.get("provider"):
                                    publisher = content["provider"].get("displayName", publisher)

                            st.markdown(f"🔗 **[{title}]({link})**")
                            st.caption(f"제공: {publisher}")
                            st.write("---")
                    else:
                        st.info("현재 제공되는 관련 뉴스가 없습니다.")

                with tab4:
                    st.markdown("#### 🏢 기업 상세 설명 (Business Summary)")
                    st.write(summary)
            else:
                st.warning("선택한 날짜 범위 내에 데이터가 존재하지 않습니다. 날짜 범위를 조정해 보세요.")
        else:
            st.error(f"티커 기호 '{ticker_input}'를 찾을 수 없거나 올바르지 않습니다. 정확한 티커를 입력해주세요. (예: Apple -> AAPL, 삼성전자 -> 005930.KS)")
else:
    st.info("왼쪽 사이드바에서 티커를 입력하여 검색을 시작하세요!")

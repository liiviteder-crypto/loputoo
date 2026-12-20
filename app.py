
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="NordTech Analytics Dashboard", layout="wide")

# 1. Andmete laadimine ja puhastamine
@st.cache_data
def load_data():
    # Tellimused
    df_o = pd.read_csv('orders_raw.csv')
    df_o['Date'] = pd.to_datetime(df_o['Date'], errors='coerce')
    df_o['Price_Clean'] = df_o['Price'].astype(str).str.replace('$', '').str.replace('EUR', '').str.replace(',', '.').str.strip()
    df_o['Price_Clean'] = pd.to_numeric(df_o['Price_Clean'], errors='coerce')
    df_o['Revenue'] = df_o['Price_Clean'] * df_o['Quantity']
    df_o['Product_Category'] = df_o['Product_Category'].astype(str).str.strip()
    df_o['Customer_ID'] = df_o['Customer_ID'].astype(str).str.strip()
    
    # Tagastused
    df_r = pd.read_excel('returns_messy.xlsx')
    df_r['Original_Tx_ID'] = df_r['Original_Tx_ID'].astype(str).str.replace('Ref:', '', case=False).str.strip()
    df_r['Original_Tx_ID'] = pd.to_numeric(df_r['Original_Tx_ID'], errors='coerce')
    
    # Ühendame tagastused
    df_merged_o = pd.merge(df_o, df_r, left_on='Transaction_ID', right_on='Original_Tx_ID', how='left')
    df_merged_o['Is_Returned'] = df_merged_o['Return_ID'].notna()
    
    # Piletid
    df_t = pd.read_json('customer_tickets.jsonl', lines=True)
    df_t['Customer_ID'] = df_t['Customer_ID'].astype(str).str.strip()
    
    return df_merged_o, df_t

df_orders_ret, df_tickets = load_data()

# 2. KÜLGRIBA (FILTRID)
st.sidebar.title("Filtrid")

categories = ["Kõik"] + list(df_orders_ret['Product_Category'].unique())
selected_cat = st.sidebar.selectbox("Tootekategooria", categories)

# Kuupäeva filter
min_date = df_orders_ret['Date'].min()
max_date = df_orders_ret['Date'].max()

if pd.notna(min_date) and pd.notna(max_date):
    selected_dates = st.sidebar.date_input("Ajavahemik", [min_date.date(), max_date.date()])
else:
    selected_dates = None

# Filtreerimine
filtered_orders = df_orders_ret.copy()
filtered_tickets = df_tickets.copy()

if selected_cat != "Kõik":
    filtered_orders = filtered_orders[filtered_orders['Product_Category'] == selected_cat]
    valid_customers = filtered_orders['Customer_ID'].unique()
    filtered_tickets = filtered_tickets[filtered_tickets['Customer_ID'].isin(valid_customers)]

if selected_dates and len(selected_dates) == 2:
    start_date, end_date = selected_dates
    filtered_orders = filtered_orders[(filtered_orders['Date'].dt.date >= start_date) & (filtered_orders['Date'].dt.date <= end_date)]

# 3. PEALEHT & KPI-D
st.title("📈 NordTech Juhtkonna Andmelaud")
st.markdown("Interaktiivne ülevaade müügituludest, toodete tagastustest ning klienditoe murekohtadest.")

col1, col2, col3 = st.columns(3)

with col1:
    total_rev = filtered_orders['Revenue'].sum()
    st.metric("Kogutulu (Käive)", f"{total_rev:,.2f} €")

with col2:
    return_count = filtered_orders['Is_Returned'].sum()
    return_rate = (return_count / len(filtered_orders) * 100) if len(filtered_orders) > 0 else 0
    st.metric("Tagastuste määr (% tellimustest)", f"{return_rate:.2f} %", f"{return_count} tagastust")

with col3:
    tickets_count = len(filtered_tickets)
    st.metric("Klienditoe piletite arv", f"{tickets_count} tk")

# 4. VISUALISEERINGUD
st.write("## Ülevaatlikud graafikud")

g1, g2 = st.columns(2)

with g1:
    daily_sales = filtered_orders.groupby(filtered_orders['Date'].dt.date).agg(
        Müük=('Revenue', 'sum'),
        Tellimused=('Transaction_ID', 'count')
    ).reset_index()
    fig_trend = px.line(daily_sales, x='Date', y='Müük', title='Päevane müügitulu trend (€)', labels={'Müük':'Tulu (€)', 'Date':'Kuupäev'})
    st.plotly_chart(fig_trend, use_container_width=True)

with g2:
    def quick_label(subject):
        subj = str(subject).lower()
        if 'refund' in subj or 'money' in subj or 'return' in subj: return 'Tagastus/Raha tagasi'
        elif 'working' in subj or 'fail' in subj or 'broken' in subj or 'app' in subj or 'lock' in subj: return 'Tehniline rike / Defekt'
        elif 'delivery' in subj or 'late' in subj or 'shipping' in subj: return 'Tarne / Kohaletoimetamine'
        else: return 'Üldine päring'
    
    filtered_tickets['Teema'] = filtered_tickets['Subject'].apply(quick_label)
    ticket_themes = filtered_tickets['Teema'].value_counts().reset_index()
    
    fig_pie = px.pie(ticket_themes, values='count', names='Teema', title='Kliendikaebuste jaotuvus teemade lõikes')
    st.plotly_chart(fig_pie, use_container_width=True)

# 5. DETAILNE ANDMETABEL
st.write("## Viimased probleemid ja piletid")
st.dataframe(filtered_tickets[['Ticket_ID', 'Date_Logged', 'Subject', 'Message_Body']].head(100), use_container_width=True)

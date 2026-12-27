from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
BASE = Path(__file__).parent
RAW = BASE / "1797833337810-zippto_night_owl_v1.1"
SMALL, USERS = BASE / "dashboard_data.csv.gz", BASE / "experiment_users.csv"
LAUNCH = "2026-09-28"
ORANGE, GREEN, GREY = "#f26b1d", "#11644f", "#8593a3"

def make_small_files():
    """Runs once on your laptop: keeps only what the dashboard needs."""
    o = pd.read_csv(BASE / "cleaned_orders.csv")
    r = pd.read_csv(BASE / "cleaned_refunds.csv")
    a = pd.read_csv(RAW / "experiment_assignment.csv")
    c = pd.read_csv(RAW / "customers.csv")
    o["refund"] = o.order_id.map(-r.groupby("original_order_id").gmv.sum()).fillna(0)
    o["group"] = o.customer_id.map(a.set_index("customer_id").experiment_group)
    o = o[o.created_at_ist >= LAUNCH]
    o[["customer_id", "city", "created_at_ist", "gmv", "discount", "delivery_fee",
       "promised_minutes", "delivered_minutes", "refund", "group"]].to_csv(SMALL, index=False)
    a.merge(c[["customer_id", "city"]]).groupby(["city", "experiment_group"]).size() \
        .rename("users").reset_index().to_csv(USERS, index=False)

@st.cache_data
def load():
    if not SMALL.exists():
        make_small_files()
    d = pd.read_csv(SMALL)
    d["hour"] = d.created_at_ist.str[11:13].astype(int)
    d["date"] = d.created_at_ist.str[:10]
    d["period"] = d.hour.lt(4).map({True: "Night", False: "Day"})
    rider = d.hour.map(lambda h: 58 if h < 4 else 42 if h < 6 or h >= 22 else 34)
    d["margin"] = 0.22 * (d.gmv - d.discount) + d.delivery_fee - rider - 7
    d["on_time"] = d.delivered_minutes <= d.promised_minutes
    return d, pd.read_csv(USERS)

d, users = load()
nights = d.date.nunique()

def store_cost(cities):          # 4 night stores per city, Rs 2300 per store per night
    return cities * 4 * 2300 * nights

st.markdown("""<style>
.stApp {background:#f6f7f2; color:#17324d;}
.block-container {max-width:100% !important; padding:2.5rem 1.8rem;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#0b4a3a,#062b22);}
[data-testid="stSidebar"] * {color:#fff !important;}
h3 {color:#17324d !important;}
[data-testid="stCaptionContainer"] * {color:#526175 !important;}
[data-testid="stVerticalBlockBorderWrapper"]:has(.js-plotly-plot) {background:#fff; border-radius:12px;}
.hero {background:linear-gradient(110deg,#062b22,#11644f 70%,#1d7a5f); border-radius:18px; padding:26px 32px;
  display:flex; justify-content:space-between; align-items:center; gap:20px; flex-wrap:wrap;}
.hero .title {color:#fff; font-size:3rem; font-weight:800; line-height:1.1;}
.hero .title b {color:#ff8a3d;}
.hero .sub {color:#d5ebe3; margin-top:8px;}
.answer {border-left:5px solid #f26b1d; background:rgba(255,255,255,.1); color:#fff; padding:14px 20px;
  border-radius:10px; font-size:1.15rem; font-weight:600; max-width:420px;}
.kpi {background:#fff; border-radius:14px; border-top:5px solid var(--c); padding:16px; display:flex; gap:14px;
  align-items:center; box-shadow:0 4px 14px rgba(0,0,0,.08); margin:6px 0; min-height:130px;}
.kpi i {font-style:normal; font-size:1.6rem; background:var(--c); border-radius:50%; min-width:56px; height:56px;
  display:flex; align-items:center; justify-content:center;}
.kpi small {color:#526175; font-weight:700; text-transform:uppercase;}
.kpi div.v {color:var(--c); font-size:2.2rem; font-weight:800; line-height:1.2;}
.kpi span {color:#526175; font-size:.85rem;}
.sec {font-size:1.35rem; font-weight:700; margin:18px 0 6px; color:#17324d;}
.sec b {background:#11644f; color:#ff9a52; border-radius:8px; padding:3px 13px; margin-right:12px;}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## 🦉 Zippto\n### Night Owl")
    city = st.radio("City", ["All cities"] + sorted(d.city.unique()))
    st.markdown("---")
    st.markdown("🌙 **Night:** 12 AM to 4 AM\n\n☀️ **Day:** all other hours\n\n📅 Since 28 Sep 2026")
f, u, n_cities = d, users, 4
if city != "All cities":
    f, u, n_cities = d[d.city == city], users[users.city == city], 1

night, day = f[f.period == "Night"], f[f.period == "Day"]
night_margin = (night.margin.sum() - store_cost(n_cities)) / len(night)
day_margin = day.margin.mean()
repeat = (night.customer_id.value_counts() >= 2).mean() * 100
per_user = night.group.value_counts() / u.groupby("experiment_group").users.sum()
lift = (per_user["free_delivery"] / per_user["control"] - 1) * 100

def card(col, label, value, color, note):
    col.markdown(f'<div class="card" style="--c:{color}"><small>{label}</small><div>{value}</div><span>{note}</span></div>',
                 unsafe_allow_html=True)

def money(x):
    return f"{'−' if x < 0 else ''}₹{abs(x):.2f}"

def money(x):
    return f"{'−' if x < 0 else ''}₹{abs(x):.2f}"

answer = "losing money" if night_margin < 0 else "making money"
st.markdown(f"""<div class="hero"><div><div class="title">🦉 Zippto <b>Night Owl</b></div>
<div class="sub">Are midnight-to-4 AM orders making money? · {city} · delivered orders since 28 Sep 2026</div></div>
<div class="answer">Night orders are {answer}.<br>Day orders earn {money(day_margin)} each.</div></div>""",
            unsafe_allow_html=True)

def card(col, icon, label, value, color, note):
    col.markdown(f'<div class="kpi" style="--c:{color}"><i>{icon}</i><section><small>{label}</small>'
                 f'<div class="v">{value}</div><span>{note}</span></section></div>', unsafe_allow_html=True)

a, b, c, e = st.columns(4)
card(a, "💸", "Profit per night order", money(night_margin), "#c0391b" if night_margin < 0 else GREEN,
     "after rider, packing and store cost")
card(b, "🌱", "Profit per day order", money(day_margin), GREEN, "after rider and packing cost")
card(c, "🕛", "Night share of orders", f"{len(night) / len(f) * 100:.2f}%", GREEN, "of all orders since launch")
card(e, "🔁", "Night customers who reorder", f"{repeat:.2f}%", ORANGE, "placed 2 or more night orders")

def show(col, fig, note=""):
    with col.container(border=True):
        st.plotly_chart(fig, theme=None, config={"displayModeBar": False})
        if note:
            st.caption("🟠 " + note)

def style(fig, title, height):
    fig.update_layout(template="plotly_white", height=height, title=title, showlegend=False,
                      font=dict(color="#17324d", size=13), margin=dict(l=10, r=20, t=50, b=10))
    return fig

def hbar(labels, values, texts, title, colors):
    fig = go.Figure(go.Bar(x=list(values), y=list(labels), orientation="h", text=texts,
                           textposition="outside", marker_color=colors, cliponaxis=False))
    low, high = min(0, min(values)), max(0, max(values))
    pad = (high - low) * 0.25
    fig.update_xaxes(visible=False, range=[low - (pad if low < 0 else 0), high + pad])
    fig.update_yaxes(autorange="reversed", ticksuffix="  ")
    return style(fig, title, 220)

def section(n, text):
    st.markdown(f'<div class="sec"><b>{n}</b>{text}</div>', unsafe_allow_html=True)

section(1, "How are night orders different from day orders?")
g = f.groupby("period")
aov, ontime = g.gmv.mean(), g.on_time.mean() * 100
refund = g.refund.sum() / g.gmv.sum() * 100

def compare(x, more, less):
    return f"Night orders {more if x['Night'] > x['Day'] else less} than day orders."

items = [(aov, "Average order value (₹)", "₹{:.2f}", compare(aov, "are bigger", "are smaller")),
         (ontime, "Delivered on time (%)", "{:.2f}%",
          compare(ontime, "arrive on time more often", "arrive on time less often")),
         (refund, "Money refunded (%)", "{:.2f}%", compare(refund, "get more refunds", "get fewer refunds"))]
for col, (x, title, fmt, note) in zip(st.columns(3), items):
    vals = [x["Night"], x["Day"]]
    show(col, hbar(["Night", "Day"], vals, [fmt.format(v) for v in vals], title, [ORANGE, GREEN]), note)

h = f.groupby("hour").size().reindex(range(24), fill_value=0)
names = [f"{(x % 12) or 12} {'AM' if x < 12 else 'PM'}" for x in range(24)]
fig = go.Figure(go.Bar(x=names, y=h.values, marker_color=[ORANGE] * 4 + [GREEN] * 20,
                       text=[f"{v:,}" for v in h.values], textposition="outside", cliponaxis=False))
fig.update_yaxes(visible=False)
show(st, style(fig, "Total orders by hour (orange = night)", 280))

section(2, "Which city loses the most? (always shows all four)")
rows = []
for name, x in d.groupby("city"):
    nx = x[x.period == "Night"]
    rows.append((name, (nx.margin.sum() - store_cost(1)) / len(nx), (x.gmv.sum() - x.refund.sum()) / 1e7))
t = pd.DataFrame(rows, columns=["city", "margin", "gmv"])
m, n = t.sort_values("margin"), t.sort_values("gmv", ascending=False)
a, b = st.columns(2)
show(a, hbar(m.city, m.margin, [money(v) for v in m.margin], "Night profit per order (₹)", ORANGE),
     f"{m.city.iloc[0]} loses the most on each night order.")
show(b, hbar(n.city, n.gmv, [f"₹{v:.2f} Cr" for v in n.gmv], "Net sales (₹ crore)", GREEN),
     "Total sales after refunds, day and night.")

section(3, "Did free delivery help?")
groups = ["control", "free_delivery"]
orders_u = per_user[groups]
margin = night.groupby("group").margin.mean()[groups]
value = orders_u * margin
charts = [(orders_u, "Night orders per user", "{:.4f}", "Free delivery brought more orders."),
          (margin, "Profit per night order (₹)*", "₹{:.2f}", "But each order earned less."),
          (value, "Profit per user (₹)*", "₹{:.2f}", "So each user earned less overall.")]
for col, (x, title, fmt, note) in zip(st.columns(3), charts):
    show(col, hbar(["No offer", "Free delivery"], x.values, [fmt.format(v) for v in x.values], title,
                   [GREY, ORANGE]), note)
st.caption(f"Orders per user changed by {lift:+.2f}%.  *Before night store cost.")

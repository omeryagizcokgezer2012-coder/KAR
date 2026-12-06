import random
import time

import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
import requests
import streamlit as st

try:
    from winotify import Notification, audio
    WINOTIFY_VAR = True
except ImportError:
    WINOTIFY_VAR = False

# ------------------------------------------------------------------
# AYARLAR
# ------------------------------------------------------------------
NTFY_KANALI = "izmit_kar_alarmi_9988"
ALARM_BEKLEME_SN = 3 * 3600
HARITA_STILI = "dark_no_labels"
API_ADRES = "https://api.open-meteo.com/v1/forecast"

BOLGELER = {
    "İzmit Merkez": {"lat": 40.7654, "lon": 29.9408},
    "Kartepe": {"lat": 40.6667, "lon": 30.1000},
    "Başiskele": {"lat": 40.7136, "lon": 29.9325},
    "Gölcük": {"lat": 40.7167, "lon": 29.8167},
    "Körfez": {"lat": 40.7667, "lon": 29.7833},
    "Darıca": {"lat": 40.7628, "lon": 29.3753},
    "Gebze": {"lat": 40.8028, "lon": 29.4307},
    "Kandıra": {"lat": 41.0703, "lon": 30.1522},
    "İstanbul": {"lat": 41.0082, "lon": 28.9784},
    "Uludağ (Bursa)": {"lat": 40.0694, "lon": 29.2217},
}
BOL_ISIMLERI = list(BOLGELER.keys())

# seviye: 0 yok, 1 az (yesil), 2 az-orta (sari), 3 orta (turuncu), 4 cok (kirmizi)
SEVIYE_ADI = ["Kar yok", "Az kar", "Az - orta kar", "Orta - kuvvetli kar", "Çok yoğun kar"]
SEVIYE_RENK = [
    [148, 163, 184, 110],
    [34, 197, 94, 210],
    [234, 179, 8, 215],
    [249, 115, 22, 225],
    [239, 68, 68, 240],
]
SEVIYE_HEX = ["#94a3b8", "#22c55e", "#eab308", "#f97316", "#ef4444"]
SEVIYE_EMOJI = ["⚪", "🟢", "🟡", "🟠", "🔴"]
SEVIYE_YARICAP = [3500, 5000, 6500, 8000, 10000]
KAR_KODLARI = [71, 73, 75, 77, 85, 86]

st.set_page_config(page_title="Kocaeli & Marmara Kar Radarı", page_icon="❄️", layout="wide")

# ------------------------------------------------------------------
# CSS
# ------------------------------------------------------------------
STIL = """
<style>
.stApp {
    background: linear-gradient(135deg, #020617, #0b1d3a, #0f172a, #052b3b);
    background-size: 400% 400%;
    animation: aurora 20s ease infinite;
    color: #f8fafc;
}
@keyframes aurora {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
[data-testid="stSidebar"] {
    background: rgba(15, 23, 42, 0.85);
    backdrop-filter: blur(16px);
    border-right: 1px solid rgba(56, 189, 248, 0.25);
}
.ust { display: flex; align-items: center; gap: 16px; }
.radar-ikon {
    position: relative; width: 48px; height: 48px; border-radius: 50%;
    background: conic-gradient(rgba(56,189,248,0), rgba(56,189,248,0.9));
    box-shadow: 0 0 20px rgba(56,189,248,0.5);
    animation: don 3s linear infinite;
}
.radar-ikon::after {
    content: ""; position: absolute; inset: 5px; border-radius: 50%; background: #0b1220;
}
@keyframes don { to { transform: rotate(360deg); } }
.baslik {
    font-size: 2.2rem; font-weight: 800;
    background: linear-gradient(90deg, #38bdf8, #e0f2fe, #38bdf8);
    background-size: 200% auto;
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    animation: parilti 4s linear infinite;
}
@keyframes parilti { to { background-position: 200% center; } }
.ticker {
    overflow: hidden; white-space: nowrap; border-radius: 12px;
    background: rgba(30, 41, 59, 0.5); border: 1px solid rgba(148, 163, 184, 0.15);
    padding: 8px 0; margin: 12px 0 18px 0;
}
.ticker span {
    display: inline-block; padding-left: 100%; color: #cbd5e1; font-size: 0.9rem;
    animation: kay 45s linear infinite;
}
@keyframes kay { to { transform: translateX(-100%); } }
.radar-card {
    background: rgba(30, 41, 59, 0.55);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(148, 163, 184, 0.2);
    border-radius: 16px;
    padding: 20px;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
    transition: transform 0.25s ease, border-color 0.25s ease;
    animation: yuksel 0.7s ease backwards, nabiz 4s ease-in-out 0.7s infinite;
}
.radar-card:hover { transform: translateY(-4px); border-color: rgba(56, 189, 248, 0.6); }
@keyframes yuksel { from { opacity: 0; transform: translateY(18px); } to { opacity: 1; transform: none; } }
@keyframes nabiz {
    0%, 100% { box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4); }
    50% { box-shadow: 0 8px 32px rgba(56, 189, 248, 0.25); }
}
.radar-card.alarm {
    border-color: rgba(239, 68, 68, 0.8);
    animation: yuksel 0.7s ease backwards, alarmnabiz 1.2s ease-in-out 0.7s infinite;
}
@keyframes alarmnabiz {
    0%, 100% { box-shadow: 0 0 0 rgba(239, 68, 68, 0); }
    50% { box-shadow: 0 0 28px rgba(239, 68, 68, 0.65); }
}
.radar-card.alarm .card-value { color: #f87171; }
.card-title { font-size: 0.8rem; color: #94a3b8; text-transform: uppercase; letter-spacing: 1px; }
.card-value { font-size: 2rem; font-weight: 700; color: #38bdf8; margin-top: 6px; }
.card-sub { font-size: 0.85rem; color: #cbd5e1; margin-top: 4px; }
.sira { display: flex; align-items: center; gap: 12px; margin: 9px 0; }
.sira-ad { width: 150px; color: #e2e8f0; font-size: 0.9rem; }
.sira-kutu { flex: 1; height: 12px; background: rgba(148, 163, 184, 0.15); border-radius: 8px; overflow: hidden; }
.sira-dolgu { height: 100%; border-radius: 8px; animation: genis 1.4s ease-out backwards; }
@keyframes genis { from { width: 0; } }
.sira-deger { width: 120px; text-align: right; color: #cbd5e1; font-size: 0.85rem; }
.kar-dis {
    position: fixed; top: -8%; z-index: 9999; pointer-events: none; user-select: none;
    animation: dus linear infinite;
}
.kar-ic {
    display: block; color: #ffffff; text-shadow: 0 0 6px rgba(186, 230, 253, 0.9);
    animation: salin ease-in-out infinite alternate;
}
@keyframes dus { from { transform: translateY(-8vh); } to { transform: translateY(108vh); } }
@keyframes salin {
    from { transform: translateX(-18px) rotate(0deg); }
    to { transform: translateX(18px) rotate(180deg); }
}
</style>
"""
st.markdown(STIL, unsafe_allow_html=True)


def kar_html(adet):
    r = random.Random(11)
    simgeler = ["❄", "❅", "❆"]
    parcalar = []
    for i in range(adet):
        sol = r.uniform(0, 100)
        boyut = r.uniform(0.7, 1.9)
        sure = r.uniform(7, 16)
        gecikme = r.uniform(0, sure)
        sallan = r.uniform(2.5, 5.5)
        opak = min(0.9, 0.35 + 0.2 * boyut)
        bulanik = 1.2 if boyut > 1.6 else 0
        parcalar.append(
            '<div class="kar-dis" style="left:' + format(sol, ".1f") + '%;animation-duration:'
            + format(sure, ".1f") + 's;animation-delay:-' + format(gecikme, ".1f") + 's;opacity:'
            + format(opak, ".2f") + '"><span class="kar-ic" style="font-size:' + format(boyut, ".2f")
            + 'em;animation-duration:' + format(sallan, ".1f") + 's;filter:blur('
            + format(bulanik, ".1f") + 'px)">' + simgeler[i % 3] + '</span></div>'
        )
    return "".join(parcalar)


# ------------------------------------------------------------------
# YARDIMCI FONKSIYONLAR
# ------------------------------------------------------------------
def ascii_yap(s):
    return s.translate(str.maketrans("İıŞşĞğÜüÖöÇç", "IiSsGgUuOoCc"))


def kod_metni(k):
    if k is None:
        return "Bilinmiyor"
    k = int(k)
    if k == 0:
        return "Açık"
    if k == 1:
        return "Çoğunlukla açık"
    if k == 2:
        return "Parçalı bulutlu"
    if k == 3:
        return "Kapalı"
    if k in (45, 48):
        return "Sisli"
    if 51 <= k <= 57:
        return "Çiseleme"
    if 61 <= k <= 67:
        return "Yağmur"
    if k == 71:
        return "Hafif kar"
    if k == 73:
        return "Orta şiddetli kar"
    if k == 75:
        return "Yoğun kar"
    if k == 77:
        return "Kar taneleri"
    if 80 <= k <= 82:
        return "Sağanak yağmur"
    if k == 85:
        return "Hafif kar sağanağı"
    if k == 86:
        return "Yoğun kar sağanağı"
    if k >= 95:
        return "Gök gürültülü fırtına"
    return "Değişken"


def seviye_saatlik(cm):
    if cm < 0.05:
        return 0
    if cm < 0.5:
        return 1
    if cm < 1.5:
        return 2
    if cm < 3:
        return 3
    return 4


def seviye_toplam(cm):
    if cm < 0.05:
        return 0
    if cm < 2:
        return 1
    if cm < 5:
        return 2
    if cm < 10:
        return 3
    return 4


def bildirim_gonder(baslik_pc, baslik_ntfy, mesaj, pc_aktif=True, redmi_aktif=True):
    giden = []
    if pc_aktif and WINOTIFY_VAR:
        try:
            toast = Notification(app_id="Kocaeli Kar Radarı", title=baslik_pc, msg=mesaj, duration="long")
            toast.set_audio(audio.Default, loop=False)
            toast.show()
            giden.append("PC")
        except Exception:
            pass
    if redmi_aktif:
        try:
            ntfy_url = "https://ntfy.sh/" + NTFY_KANALI
            requests.post(
                ntfy_url,
                data=mesaj.encode("utf-8"),
                headers={"Title": baslik_ntfy, "Priority": "high", "Tags": "snowflake"},
                timeout=5,
            )
            giden.append("Redmi")
        except Exception:
            pass
    return giden


def alarm_gonderilebilir(bolge):
    son = st.session_state.setdefault("son_alarm", {})
    simdi = time.time()
    if simdi - son.get(bolge, 0) > ALARM_BEKLEME_SN:
        son[bolge] = simdi
        return True
    return False


# ------------------------------------------------------------------
# VERI (Open-Meteo: tek istekle tum bolgeler)
# ------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Hava durumu modelleri okunuyor...")
def tum_veriyi_cek(enlemler, boylamlar):
    params = {
        "latitude": ",".join(str(x) for x in enlemler),
        "longitude": ",".join(str(x) for x in boylamlar),
        "current": "temperature_2m,snowfall,weather_code,wind_speed_10m",
        "hourly": "temperature_2m,snowfall,precipitation_probability,snow_depth",
        "timezone": "Europe/Istanbul",
        "forecast_days": 2,
    }
    r = requests.get(API_ADRES, params=params, timeout=20)
    data = r.json()
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(str(data.get("reason", "Bilinmeyen API hatası")))
    if r.status_code != 200:
        raise RuntimeError("Sunucu kodu: " + str(r.status_code))
    if isinstance(data, dict):
        data = [data]
    return data


def veriyi_isle(d):
    cur = d["current"]
    h = d["hourly"]
    zaman = h["time"]
    n = len(zaman)
    simdi = str(cur["time"])[:13] + ":00"
    idx = zaman.index(simdi) if simdi in zaman else 0

    kar = [float(x or 0.0) for x in h["snowfall"]]
    sic = [float(x or 0.0) for x in h["temperature_2m"]]
    derinlik = h.get("snow_depth") or [0.0] * n
    ihtimal = h.get("precipitation_probability") or []

    kod = cur.get("weather_code")
    kar_simdi = float(cur.get("snowfall") or 0.0)
    return {
        "sicaklik": float(cur["temperature_2m"]),
        "kar_simdi": kar_simdi,
        "kod": kod,
        "kar_kodu": (kod is not None and int(kod) in KAR_KODLARI),
        "ruzgar": float(cur.get("wind_speed_10m") or 0.0),
        "saatler": list(zaman),
        "sicakliklar": sic,
        "kar_seri": kar,
        "simdi_idx": idx,
        "simdi_zaman": zaman[idx],
        "toplam_24": sum(kar[idx:idx + 24]),
        "maks_saatlik": max(kar[idx:idx + 24]) if kar[idx:idx + 24] else 0.0,
        "yer_kar_cm": float(derinlik[idx] or 0.0) * 100.0,
        "ihtimal": float(ihtimal[idx]) if len(ihtimal) > idx and ihtimal[idx] is not None else None,
    }


# ------------------------------------------------------------------
# YAN MENU
# ------------------------------------------------------------------
st.sidebar.markdown("## 🌨️ Radar Kontrol Merkezi")
secilen_bolge = st.sidebar.selectbox("Odaklanılacak bölge:", BOL_ISIMLERI)
harita_modu = st.sidebar.radio(
    "Harita neyi göstersin?",
    ["Önümüzdeki 24 saat (toplam kar)", "Şu an (saatlik kar)"],
)
simulasyon = st.sidebar.toggle("🎨 Renk simülasyonu (test)", value=False)

st.sidebar.markdown("---")
st.sidebar.markdown("### 📲 Alarm ayarları")
esik = st.sidebar.slider("Alarm eşiği (24 saatte cm kar)", 0.5, 20.0, 2.0, 0.5)
alarm_bolgeleri = st.sidebar.multiselect("Alarm verilecek bölgeler:", BOL_ISIMLERI, default=["İzmit Merkez"])
pc_aktif = st.sidebar.checkbox("💻 PC masaüstü uyarısı", value=True)
redmi_aktif = st.sidebar.checkbox("📱 Redmi telefon uyarısı", value=True)
oto_takip = st.sidebar.checkbox("🔄 Otomatik takip (15 dk)", value=False)

if st.sidebar.button("🔔 Sistem testi gönder", use_container_width=True):
    sonuc = bildirim_gonder(
        "KAR RADARI AKTİF",
        "KAR RADARI AKTIF",
        "Canlı radar bağlantısı doğrulandı.",
        pc_aktif,
        redmi_aktif,
    )
    if sonuc:
        st.sidebar.success("Ulaştı: " + " + ".join(sonuc))
    else:
        st.sidebar.error("Bildirim gönderilemedi.")

# ------------------------------------------------------------------
# VERIYI AL
# ------------------------------------------------------------------
enlemler = tuple(b["lat"] for b in BOLGELER.values())
boylamlar = tuple(b["lon"] for b in BOLGELER.values())

try:
    ham = tum_veriyi_cek(enlemler, boylamlar)
    veriler = [veriyi_isle(d) for d in ham]
except Exception as e:
    st.error("⚠️ Hava durumu verisi alınamadı: " + str(e))
    if st.button("🔄 Tekrar dene"):
        st.rerun()
    st.stop()

SIM_TOPLAM = [1.2, 12.0, 4.0, 7.0, 0.5, 6.0, 15.0, 3.0, 9.0, 0.0]
if simulasyon:
    for i, v in enumerate(veriler):
        t = SIM_TOPLAM[i % len(SIM_TOPLAM)]
        v["toplam_24"] = t
        v["kar_simdi"] = t / 10.0
        v["sicaklik"] = -2.5 if t > 4 else 1.5
        v["kar_kodu"] = False

veri_map = dict(zip(BOL_ISIMLERI, veriler))
saatlik_mod = harita_modu.startswith("Şu an")

harita_verisi = []
for isim, v in veri_map.items():
    deger = v["kar_simdi"] if saatlik_mod else v["toplam_24"]
    sev = seviye_saatlik(deger) if saatlik_mod else seviye_toplam(deger)
    b = BOLGELER[isim]
    harita_verisi.append({
        "isim": isim,
        "lat": b["lat"],
        "lon": b["lon"],
        "renk": SEVIYE_RENK[sev],
        "seviye": sev,
        "durum": SEVIYE_EMOJI[sev] + " " + SEVIYE_ADI[sev],
        "sic_txt": format(v["sicaklik"], ".1f"),
        "simdi_txt": format(v["kar_simdi"], ".1f"),
        "toplam_txt": format(v["toplam_24"], ".1f"),
        "yaricap": SEVIYE_YARICAP[sev],
        "halka_yaricap": SEVIYE_YARICAP[sev] * 1.7,
    })

aktif = veri_map[secilen_bolge]
aktif_satir = next(x for x in harita_verisi if x["isim"] == secilen_bolge)


def alarm_kosulu(v):
    return v["kar_simdi"] > 0.05 or v["kar_kodu"] or v["toplam_24"] >= esik


# Kar animasyonu: secili bolgedeki kar siddetine gore yogunlasir
kar_adedi = [18, 30, 45, 60, 80][aktif_satir["seviye"]]
st.markdown(kar_html(kar_adedi), unsafe_allow_html=True)

# ------------------------------------------------------------------
# ALARMLAR
# ------------------------------------------------------------------
gonderilenler = []
if not simulasyon:
    for isim in alarm_bolgeleri:
        v = veri_map[isim]
        if alarm_kosulu(v) and alarm_gonderilebilir(isim):
            mesaj = (
                isim + ": şu an " + format(v["kar_simdi"], ".1f") + " cm/saat, 24 saatte toplam "
                + format(v["toplam_24"], ".1f") + " cm kar bekleniyor. Sıcaklık "
                + format(v["sicaklik"], ".1f") + " °C."
            )
            giden = bildirim_gonder(
                "❄️ KAR ALARMI: " + isim,
                "KAR ALARMI: " + ascii_yap(isim),
                mesaj,
                pc_aktif,
                redmi_aktif,
            )
            if giden:
                gonderilenler.append(isim + " (" + " + ".join(giden) + ")")

# ------------------------------------------------------------------
# ARAYUZ
# ------------------------------------------------------------------
st.markdown(
    '<div class="ust"><div class="radar-ikon"></div>'
    '<div class="baslik">Marmara & Kocaeli Canlı Kar Radarı</div></div>',
    unsafe_allow_html=True,
)

ticker_parcalari = []
for x in harita_verisi:
    ticker_parcalari.append(x["durum"].split(" ")[0] + " " + x["isim"] + ": " + x["toplam_txt"] + " cm (24 saat)")
st.markdown(
    '<div class="ticker"><span>' + "  •  ".join(ticker_parcalari) + '</span></div>',
    unsafe_allow_html=True,
)

if simulasyon:
    st.info("🎨 Simülasyon açık: değerler gerçek değil, renkleri test etmek içindir.")
if gonderilenler:
    st.success("Bildirim gönderildi: " + ", ".join(gonderilenler))

aktif_alarm = alarm_kosulu(aktif)
c1, c2, c3, c4 = st.columns(4)

with c1:
    ek = " • Rüzgâr " + format(aktif["ruzgar"], ".0f") + " km/s"
    st.markdown(
        '<div class="radar-card"><div class="card-title">🌡️ ' + secilen_bolge + ' sıcaklık</div>'
        '<div class="card-value">' + format(aktif["sicaklik"], ".1f") + ' °C</div>'
        '<div class="card-sub">' + kod_metni(aktif["kod"]) + ek + '</div></div>',
        unsafe_allow_html=True,
    )
with c2:
    sev_s = seviye_saatlik(aktif["kar_simdi"])
    alt = SEVIYE_EMOJI[sev_s] + " " + SEVIYE_ADI[sev_s]
    if aktif["ihtimal"] is not None:
        alt += " • Yağış ihtimali %" + format(aktif["ihtimal"], ".0f")
    st.markdown(
        '<div class="radar-card"><div class="card-title">❄️ Şu an kar</div>'
        '<div class="card-value">' + format(aktif["kar_simdi"], ".1f") + ' cm/saat</div>'
        '<div class="card-sub">' + alt + '</div></div>',
        unsafe_allow_html=True,
    )
with c3:
    sev_t = seviye_toplam(aktif["toplam_24"])
    alt = SEVIYE_EMOJI[sev_t] + " " + SEVIYE_ADI[sev_t] + " • Yerdeki kar " + format(aktif["yer_kar_cm"], ".0f") + " cm"
    st.markdown(
        '<div class="radar-card"><div class="card-title">🧊 Önümüzdeki 24 saat</div>'
        '<div class="card-value">' + format(aktif["toplam_24"], ".1f") + ' cm</div>'
        '<div class="card-sub">' + alt + '</div></div>',
        unsafe_allow_html=True,
    )
with c4:
    sinif = "radar-card alarm" if aktif_alarm else "radar-card"
    durum = "AKTİF ALARM 🚨" if aktif_alarm else "Sakin izleme 📡"
    if aktif["kar_simdi"] > 0.05 or aktif["kar_kodu"]:
        neden = "Şu an kar yağıyor"
    elif aktif["toplam_24"] >= esik:
        neden = "24 saatte " + format(aktif["toplam_24"], ".1f") + " cm bekleniyor"
    else:
        neden = "Eşik: " + format(esik, ".1f") + " cm / 24 saat"
    st.markdown(
        '<div class="' + sinif + '"><div class="card-title">🛡️ Bildirim radarı</div>'
        '<div class="card-value" style="font-size:1.6rem;">' + durum + '</div>'
        '<div class="card-sub">' + neden + '</div></div>',
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

sol, sag = st.columns([1.15, 1])

with sol:
    baslik_harita = "Şu an (saatlik)" if saatlik_mod else "Önümüzdeki 24 saat (toplam)"
    st.markdown("### 🗺️ Bölgesel kar haritası: " + baslik_harita)
    if saatlik_mod:
        st.caption("🟢 Az (<0,5 cm/sa)  |  🟡 Az-orta (0,5-1,5)  |  🟠 Orta (1,5-3)  |  🔴 Çok yoğun (3+)  |  ⚪ Kar yok")
    else:
        st.caption("🟢 Az (<2 cm)  |  🟡 Az-orta (2-5 cm)  |  🟠 Orta (5-10 cm)  |  🔴 Çok yoğun (10+ cm)  |  ⚪ Kar yok")

    df = pd.DataFrame(harita_verisi)
    karakterler = sorted(set("".join(BOL_ISIMLERI)))

    halka = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position="[lon, lat]",
        get_radius="halka_yaricap",
        get_line_color="renk",
        stroked=True,
        filled=False,
        line_width_min_pixels=2,
    )
    nokta = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position="[lon, lat]",
        get_fill_color="renk",
        get_radius="yaricap",
        pickable=True,
        stroked=True,
        get_line_color=[255, 255, 255, 200],
        line_width_min_pixels=2,
    )
    yazi = pdk.Layer(
        "TextLayer",
        data=df,
        get_position="[lon, lat]",
        get_text="isim",
        get_size=15,
        get_color=[255, 255, 255, 255],
        get_pixel_offset=[0, -16],
        get_text_anchor="'middle'",
        get_alignment_baseline="'bottom'",
        character_set="'auto'",
    )
    gorunum = pdk.ViewState(
        latitude=BOLGELER[secilen_bolge]["lat"],
        longitude=BOLGELER[secilen_bolge]["lon"],
        zoom=8.3,
        pitch=30,
    )
    st.pydeck_chart(pdk.Deck(
        layers=[halka, nokta, yazi],
        initial_view_state=gorunum,
        map_style=HARITA_STILI,
        tooltip={
            "html": "<b>{isim}</b><br/>Sıcaklık: {sic_txt} °C<br/>Şu an: {simdi_txt} cm/saat<br/>24 saat: {toplam_txt} cm<br/>{durum}",
            "style": {"backgroundColor": "#0f172a", "color": "white"},
        },
    ))

with sag:
    st.markdown("### 📈 48 saatlik kar & sıcaklık: " + secilen_bolge)
    kar = aktif["kar_seri"]
    renkler = [SEVIYE_HEX[seviye_saatlik(x)] for x in kar]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=aktif["saatler"], y=kar, name="Kar (cm/saat)", marker_color=renkler,
    ))
    fig.add_trace(go.Scatter(
        x=aktif["saatler"], y=aktif["sicakliklar"], name="Sıcaklık (°C)", yaxis="y2",
        line=dict(color="#f43f5e", width=2.5),
    ))
    fig.add_shape(
        type="line", xref="x", yref="paper",
        x0=aktif["simdi_zaman"], x1=aktif["simdi_zaman"], y0=0, y1=1,
        line=dict(color="#e2e8f0", width=1.5, dash="dash"),
    )
    fig.add_annotation(
        x=aktif["simdi_zaman"], y=1, yref="paper", text="Şimdi", showarrow=False,
        font=dict(color="#e2e8f0"), yshift=10,
    )
    fig.add_shape(
        type="line", xref="paper", yref="y2", x0=0, x1=1, y0=0, y1=0,
        line=dict(color="rgba(148,163,184,0.5)", width=1, dash="dot"),
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 23, 42, 0.4)",
        font=dict(color="#e2e8f0"),
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", y=1.15),
        yaxis=dict(title="Kar (cm/saat)", range=[0, max(1.0, max(kar) * 1.3)], gridcolor="rgba(148,163,184,0.1)"),
        yaxis2=dict(title="Sıcaklık (°C)", overlaying="y", side="right", gridcolor="rgba(0,0,0,0)"),
    )
    st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------
# SIRALAMA
# ------------------------------------------------------------------
st.markdown("### 🏆 Önümüzdeki 24 saatte en çok kar beklenen bölgeler")
sirali = sorted(veri_map.items(), key=lambda kv: kv[1]["toplam_24"], reverse=True)
en_cok = max(10.0, sirali[0][1]["toplam_24"])
satirlar = []
for isim, v in sirali:
    sev = seviye_toplam(v["toplam_24"])
    yuzde = max(2.0, min(100.0, v["toplam_24"] / en_cok * 100.0))
    satirlar.append(
        '<div class="sira"><div class="sira-ad">' + SEVIYE_EMOJI[sev] + ' ' + isim + '</div>'
        '<div class="sira-kutu"><div class="sira-dolgu" style="width:' + format(yuzde, ".0f") + '%;background:'
        + SEVIYE_HEX[sev] + '"></div></div>'
        '<div class="sira-deger">' + format(v["toplam_24"], ".1f") + ' cm</div></div>'
    )
st.markdown("".join(satirlar), unsafe_allow_html=True)

st.caption(
    "Veri: Open-Meteo (ICON, ECMWF vb. hava tahmin modelleri), 10 dakikada bir yenilenir. "
    "Bu bir model tahminidir, gerçek radar görüntüsü değildir; dağlık bölgelerde (Kartepe, Uludağ) gerçekten farklı olabilir."
)

if oto_takip:
    try:
        from streamlit_autorefresh import st_autorefresh
        st_autorefresh(interval=15 * 60 * 1000, key="oto_yenile")
    except ImportError:
        st.sidebar.warning("Otomatik takip için: python -m pip install streamlit-autorefresh")

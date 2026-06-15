import streamlit as st
import pdfplumber
import re

# --- INICJALIZACJA STANU APLIKACJI (PAMIĘĆ SESJI) ---
if 'app_key' not in st.session_state:
    st.session_state.app_key = 0
if 'zrobione_formatki' not in st.session_state:
    st.session_state.zrobione_formatki = set()
if 'parsed_data' not in st.session_state:
    st.session_state.parsed_data = {}
if 'plik_counter' not in st.session_state:
    st.session_state.plik_counter = 1

# --- FUNKCJE PRZYCISKÓW (CALLBACKI) ---
def wyczysc_wybory():
    st.session_state.zrobione_formatki = set()
    for key in list(st.session_state.keys()):
        if key.startswith('chk_'):
            st.session_state[key] = False

def wyczysc_wszystko():
    st.session_state.app_key += 1 
    st.session_state.zrobione_formatki = set()
    st.session_state.parsed_data = {}
    st.session_state.plik_counter = 1 
    for key in list(st.session_state.keys()):
        if key.startswith('chk_'):
            del st.session_state[key]

def zaksieguj_pobranie(zaznaczone_uids):
    if zaznaczone_uids:
        for uid in zaznaczone_uids:
            st.session_state.zrobione_formatki.add(uid)
            st.session_state[f"chk_{uid}"] = False 
        st.session_state.plik_counter += 1 

# NOWOŚĆ: Funkcja do masowego zaznaczania/odznaczania formatek w jednym pliku
def zmien_zaznaczenie_pliku(nazwa_pliku, stan):
    dane = st.session_state.parsed_data.get(nazwa_pliku)
    if dane:
        for i in range(len(dane['lista'])):
            uid = f"{nazwa_pliku}_{i}"
            # Zmieniamy stan tylko dla tych formatek, które nie są jeszcze "zrobione"
            if uid not in st.session_state.zrobione_formatki:
                st.session_state[f"chk_{uid}"] = stan

# --- SILNIK ANALIZUJĄCY PDF ---
def analizuj_pdf(wczytany_plik):
    caly_tekst = ""
    tekst_podsumowania = ""
    try:
        with pdfplumber.open(wczytany_plik) as pdf:
            for strona in pdf.pages:
                tekst_strony = strona.extract_text()
                if tekst_strony:
                    caly_tekst += tekst_strony + "\n"
                    
                    niechciane_strony = [
                        "Plan sztaplowania", 
                        "Przegląd planów cięcia", 
                        "Protokół pakowania", 
                        "Przegląd płyt ochronnych"
                    ]
                    
                    czy_to_detale = any(znacznik in tekst_strony for znacznik in niechciane_strony)
                    if not czy_to_detale:
                        tekst_podsumowania += tekst_strony + "\n"

        wzorzec_tabeli = re.findall(r'(?m)^\s*(?:\d{1,3}\s+)?\d{3,4}\s+\d{3,4}\s+(\d+\.\d+)\s+\d{1,5}\b', tekst_podsumowania)
        znaleziona_grubosc = "3" 
        if wzorzec_tabeli:
            grubosc_float = float(wzorzec_tabeli[0])
            znaleziona_grubosc = str(int(grubosc_float)) if grubosc_float.is_integer() else str(grubosc_float)

        wzorzec_formatek = re.findall(r'(?m)^\s*(?:\d{1,3}\s+)?(\d{3,4})\s+(\d{3,4})\s+(?:[a-zA-Z0-9-]+\s+)?(\d+)\s+(?:\d+)\b', tekst_podsumowania)
        
        lista_formatek = []
        if wzorzec_formatek:
            for dl, szer, docelowa in wzorzec_formatek:
                lista_formatek.append({
                    "dl": dl,
                    "szer": szer,
                    "ilosc": docelowa
                })

        return {
            "grubosc": znaleziona_grubosc,
            "lista": lista_formatek,
            "sukces": True
        }
    except Exception as e:
        return {"sukces": False, "blad": str(e)}

# --- INTERFEJS WEBOWY (FRONTEND) ---
st.set_page_config(page_title="pre-HPO Optimizer", layout="wide")

st.title("pre-HPO Optimizer")
st.markdown("Wczytaj pliki, zaznacz wybrane formatki z różnych zleceń i wygeneruj wspólną listę cięć.")

wczytane_pliki = st.file_uploader("Przeciągnij pliki pCut (PDF)", type=["pdf"], accept_multiple_files=True, key=f"uploader_{st.session_state.app_key}")

st.markdown("---")

if wczytane_pliki:
    aktualne_nazwy = [p.name for p in wczytane_pliki]
    
    for nazwa in list(st.session_state.parsed_data.keys()):
        if nazwa not in aktualne_nazwy:
            del st.session_state.parsed_data[nazwa]
            
    for plik in wczytane_pliki:
        if plik.name not in st.session_state.parsed_data:
            wynik = analizuj_pdf(plik)
            if wynik["sukces"]:
                st.session_state.parsed_data[plik.name] = wynik
            else:
                st.error(f"Błąd odczytu pliku {plik.name}: {wynik['blad']}")

if st.session_state.parsed_data:
    st.markdown("### 📋 Dostępne formatki z wczytanych plików:")
    
    liczba_plikow = len(st.session_state.parsed_data)
    kolumny_plikow = st.columns(liczba_plikow)
    
    zaznaczone_dane = []
    
    # RYSOWANIE TABEL Z CHECKBOXAMI ORAZ NOWYMI PRZYCISKAMI
    for idx, (nazwa_pliku, dane) in enumerate(st.session_state.parsed_data.items()):
        with kolumny_plikow[idx]:
            st.markdown(f"**📄 {nazwa_pliku}**")
            st.caption(f"Grubość: {dane['grubosc']} mm")
            
            # --- NOWOŚĆ: Przyciski masowego zaznaczania ---
            kol_zaznacz, kol_odznacz = st.columns(2)
            with kol_zaznacz:
                st.button("☑️ Zaznacz", key=f"btn_all_{nazwa_pliku}", on_click=zmien_zaznaczenie_pliku, args=(nazwa_pliku, True), use_container_width=True)
            with kol_odznacz:
                st.button("☐ Odznacz", key=f"btn_none_{nazwa_pliku}", on_click=zmien_zaznaczenie_pliku, args=(nazwa_pliku, False), use_container_width=True)
            
            st.markdown("---")
            
            for i, f in enumerate(dane['lista']):
                uid = f"{nazwa_pliku}_{i}"
                czy_zrobione = uid in st.session_state.zrobione_formatki
                
                if czy_zrobione:
                    etykieta = f"✅ :green[**{f['dl']} x {f['szer']} (szt: {f['ilosc']})**]"
                else:
                    etykieta = f"{f['dl']} x {f['szer']} (szt: {f['ilosc']})"
                
                st.checkbox(etykieta, key=f"chk_{uid}")
                
                if st.session_state.get(f"chk_{uid}", False):
                    zaznaczone_dane.append({
                        'uid': uid,
                        'dl': f['dl'],
                        'szer': f['szer'],
                        'grubosc': dane['grubosc'],
                        'ilosc': f['ilosc']
                    })

    # --- PANEL GENEROWANIA PLIKU ---
    st.markdown("---")
    st.markdown("### ⚙️ Generowanie pliku importu")
    
    kol_typ, kol_nazwa, kol_akcja = st.columns([1, 1, 3])
    
    with kol_typ:
        typ_plyty = st.text_input("Typ płyty:", value="svbv")
    with kol_nazwa:
        domyslna_nazwa = str(st.session_state.plik_counter)
        wpisana_nazwa = st.text_input("Nazwa pliku CSV:", value=domyslna_nazwa)
        
    linie_csv = []
    zaznaczone_uids = []
    for d in zaznaczone_dane:
        linia = f"{d['dl']};{d['szer']};{d['grubosc']};{d['ilosc']};{typ_plyty}"
        linie_csv.append(linia)
        zaznaczone_uids.append(d['uid'])
        
    tekst_csv = "\n".join(linie_csv)
    czy_cos_zaznaczono = len(zaznaczone_uids) > 0

    with kol_akcja:
        st.markdown("<br>", unsafe_allow_html=True)
        st.download_button(
            label="📥 Generuj i pobierz CSV z zaznaczonych",
            data=tekst_csv if czy_cos_zaznaczono else "Brak",
            file_name=f"{wpisana_nazwa}.csv",
            mime="text/csv",
            type="primary",
            on_click=zaksieguj_pobranie,
            args=(zaznaczone_uids,),
            disabled=not czy_cos_zaznaczono
        )

    # --- PANEL RESETOWANIA ---
    st.markdown("---")
    kol_czysc1, kol_czysc2, pustka = st.columns([1, 1, 3])
    with kol_czysc1:
        st.button("🧹 Wyczyść wybory", on_click=wyczysc_wybory, help="Usuwa zielone podświetlenia i pozwala zacząć selekcję od nowa.")
    with kol_czysc2:
        st.button("🗑️ Wyczyść wszystko", on_click=wyczysc_wszystko, help="Usuwa wczytane pliki i wykonuje całkowity reset pamięci aplikacji.")
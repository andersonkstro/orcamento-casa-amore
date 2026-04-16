import io
from dataclasses import dataclass
from pathlib import Path

import streamlit as st
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


# ============================================================
# CONFIGURAÇÃO
# ============================================================
TEMPLATE_PDF = "ORÇAMENTO -  SOB Medida.pdf.pdf"
OUTPUT_NAME = "orcamento_sob_medida.pdf"

FONT_CANDIDATES = [
    "Montserrat-Light.ttf",
    "Montserrat-Regular.ttf",
    "Raleway-Light.ttf",
    "Aptos.ttf",
    "Calibri.ttf",
    "DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/Montserrat-Light.ttf",
    "C:/Windows/Fonts/arial.ttf",
]

PAGE_BG = HexColor("#E7DFDA")
CROQUI_BG = HexColor("#EFEAE5")
TEXT_COLOR = HexColor("#5E5A57")


# ============================================================
# UTILITÁRIOS
# ============================================================
def register_font() -> str:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                pdfmetrics.registerFont(TTFont("AppFont", candidate))
                return "AppFont"
            except Exception:
                pass
    return "Helvetica"


APP_FONT = register_font()


def brl(value: str) -> str:
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if not digits:
        return "R$ 0,00"

    if "," not in str(value) and "." not in str(value) and len(digits) > 2:
        whole = int(digits)
        cents_value = 0
    else:
        if len(digits) <= 2:
            whole = 0
            cents_value = int(digits)
        else:
            whole = int(digits[:-2])
            cents_value = int(digits[-2:])

    whole_formatted = f"{whole:,}".replace(",", ".")
    return f"R$ {whole_formatted},{cents_value:02d}"


def wrap_text_lines(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    words = (text or "").split()
    if not words:
        return [""]

    lines = []
    current = words[0]

    for word in words[1:]:
        test = f"{current} {word}"
        if pdfmetrics.stringWidth(test, font_name, font_size) <= max_width:
            current = test
        else:
            lines.append(current)
            current = word

    lines.append(current)
    return lines


def draw_paragraph_left(
    c,
    x: float,
    y: float,
    text: str,
    font_name: str,
    font_size: float,
    leading: float,
    max_width: float,
) -> float:
    text_obj = c.beginText(x, y)
    text_obj.setFont(font_name, font_size)
    text_obj.setLeading(leading)

    lines = wrap_text_lines(text, font_name, font_size, max_width)
    for line in lines:
        text_obj.textLine(line)

    c.drawText(text_obj)
    return y - (len(lines) * leading)


@dataclass
class OrcamentoData:
    cliente: str
    modelo: str
    corpo_busto: str
    saia: str
    cauda: str
    tecido: str
    valor_venda: str
    valor_primeiro_aluguel: str


# ============================================================
# OVERLAY PÁGINA 2
# ============================================================
def create_overlay_page_2(data: OrcamentoData) -> io.BytesIO:
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=A4)

    page_w, page_h = A4

    cover_x = 22
    cover_y = 24
    cover_w = page_w - 44
    cover_h = page_h - 48

    c.setFillColor(PAGE_BG)
    c.rect(cover_x, cover_y, cover_w, cover_h, fill=1, stroke=0)

    c.setFillColor(TEXT_COLOR)

    content_w = 360
    left = (page_w - content_w) / 2

    c.setFont(APP_FONT, 12.5)
    c.drawString(left, 760, "ORÇAMENTO – Vestido de Noiva Sob Medida")

    y = 720
    c.setFont(APP_FONT, 11)
    c.drawString(left, y, "Modelo:")
    y -= 18
    y = draw_paragraph_left(c, left, y, data.modelo, APP_FONT, 10.5, 15, content_w)

    y -= 24
    c.setFont(APP_FONT, 11.2)
    c.drawString(left, y, "DESCRIÇÃO TÉCNICA")
    y -= 22

    def draw_section(label: str, value: str, y_pos: float) -> float:
        c.setFont(APP_FONT, 10.8)
        c.drawString(left, y_pos, label)
        y_pos -= 18
        return draw_paragraph_left(c, left, y_pos, value, APP_FONT, 10.5, 15, content_w)

    y = draw_section("Corpo (busto):", data.corpo_busto, y)
    y -= 14
    y = draw_section("Saia:", data.saia, y)
    y -= 14
    y = draw_section("Cauda:", data.cauda, y)
    y -= 14
    y = draw_section("Tecido:", data.tecido, y)

    y -= 24
    c.setFont(APP_FONT, 11.2)
    c.drawString(left, y, "INVESTIMENTO")

    y -= 28
    c.setFont(APP_FONT, 10.5)
    c.drawString(left, y, "VALOR VENDA")
    y -= 19
    c.setFont(APP_FONT, 12)
    c.drawString(left, y, brl(data.valor_venda))

    y -= 32
    c.setFont(APP_FONT, 10.5)
    c.drawString(left, y, "VALOR PRIMEIRO ALUGUEL")
    y -= 19
    c.setFont(APP_FONT, 12)
    c.drawString(left, y, brl(data.valor_primeiro_aluguel))

    c.save()
    packet.seek(0)
    return packet


# ============================================================
# OVERLAY PÁGINA 3
# ============================================================
def create_overlay_page_3(croqui_bytes: bytes | None) -> io.BytesIO:
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=A4)

    if croqui_bytes:
        # área ampliada para apagar totalmente assinatura/fundo do croqui antigo
        box_x, box_y, box_w, box_h = 58, 78, 478, 650

        c.setFillColor(CROQUI_BG)
        c.rect(box_x, box_y, box_w, box_h, fill=1, stroke=0)

        try:
            image = Image.open(io.BytesIO(croqui_bytes)).convert("RGB")
            img_w, img_h = image.size

            inner_margin = 16
            fit_w = box_w - (inner_margin * 2)
            fit_h = box_h - (inner_margin * 2)

            ratio = min(fit_w / img_w, fit_h / img_h)
            new_w = img_w * ratio
            new_h = img_h * ratio

            pos_x = box_x + (box_w - new_w) / 2
            pos_y = box_y + (box_h - new_h) / 2

            c.drawImage(
                ImageReader(image),
                pos_x,
                pos_y,
                width=new_w,
                height=new_h,
                preserveAspectRatio=True,
                mask="auto",
            )
        except Exception:
            pass

    c.save()
    packet.seek(0)
    return packet


# ============================================================
# MERGE COM TEMPLATE
# ============================================================
def merge_with_template(
    template_path: str,
    overlay_page_2: io.BytesIO,
    overlay_page_3: io.BytesIO | None,
) -> bytes:
    template_reader = PdfReader(template_path)
    overlay2_reader = PdfReader(overlay_page_2)
    overlay3_reader = PdfReader(overlay_page_3) if overlay_page_3 else None
    writer = PdfWriter()

    for page_index, page in enumerate(template_reader.pages):
        if page_index == 1:
            page.merge_page(overlay2_reader.pages[0])
        elif page_index == 2 and overlay3_reader is not None:
            page.merge_page(overlay3_reader.pages[0])

        writer.add_page(page)

    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output.read()


# ============================================================
# FLUXO
# ============================================================
def next_step():
    st.session_state.step += 1


def prev_step():
    if st.session_state.step > 1:
        st.session_state.step -= 1


if "step" not in st.session_state:
    st.session_state.step = 1

st.set_page_config(page_title="Orçamento Casa Amorê", layout="centered")
st.title("Orçamento Casa Amorê Atelier")
st.caption("Preenchimento etapa por etapa para gerar PDF com base no modelo original.")

st.info(
    "Coloque o PDF modelo na mesma pasta deste app com o nome: "
    f"{TEMPLATE_PDF}"
)

with st.sidebar:
    st.subheader("Progresso")
    labels = {
        1: "Cliente",
        2: "Modelo",
        3: "Corpo (busto)",
        4: "Saia",
        5: "Cauda",
        6: "Tecido",
        7: "Valor venda",
        8: "Primeiro aluguel",
        9: "Croqui",
        10: "Gerar PDF",
    }

    for i in range(1, 11):
        prefix = "✅" if i < st.session_state.step else "➡️" if i == st.session_state.step else "•"
        st.write(f"{prefix} {labels[i]}")

cliente = st.session_state.get("cliente", "")
modelo = st.session_state.get("modelo", "")
corpo_busto = st.session_state.get("corpo_busto", "")
saia = st.session_state.get("saia", "")
cauda = st.session_state.get("cauda", "")
tecido = st.session_state.get("tecido", "")
valor_venda = st.session_state.get("valor_venda", "")
valor_primeiro_aluguel = st.session_state.get("valor_primeiro_aluguel", "")

step = st.session_state.step

if step == 1:
    st.subheader("1. Nome da cliente")
    value = st.text_input("Digite o nome da cliente", value=cliente)
    if st.button("Continuar") and value.strip():
        st.session_state.cliente = value.strip()
        next_step()
        st.rerun()

elif step == 2:
    st.subheader("2. Modelo")
    value = st.text_area("Descreva o modelo", value=modelo, height=120)
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and value.strip():
            st.session_state.modelo = value.strip()
            next_step()
            st.rerun()

elif step == 3:
    st.subheader("3. Corpo (busto)")
    value = st.text_area("Descreva o busto", value=corpo_busto, height=140)
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and value.strip():
            st.session_state.corpo_busto = value.strip()
            next_step()
            st.rerun()

elif step == 4:
    st.subheader("4. Saia")
    value = st.text_area("Descreva a saia", value=saia, height=140)
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and value.strip():
            st.session_state.saia = value.strip()
            next_step()
            st.rerun()

elif step == 5:
    st.subheader("5. Cauda")
    value = st.text_area("Descreva a cauda", value=cauda, height=120)
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and value.strip():
            st.session_state.cauda = value.strip()
            next_step()
            st.rerun()

elif step == 6:
    st.subheader("6. Tecido")
    value = st.text_area("Informe o tecido", value=tecido, height=120)
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and value.strip():
            st.session_state.tecido = value.strip()
            next_step()
            st.rerun()

elif step == 7:
    st.subheader("7. Valor de venda")
    value = st.text_input("Ex.: 15000 ou 15000,00", value=valor_venda)
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and value.strip():
            st.session_state.valor_venda = value.strip()
            next_step()
            st.rerun()

elif step == 8:
    st.subheader("8. Valor do primeiro aluguel")
    value = st.text_input("Ex.: 10000 ou 10000,00", value=valor_primeiro_aluguel)
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and value.strip():
            st.session_state.valor_primeiro_aluguel = value.strip()
            next_step()
            st.rerun()

elif step == 9:
    st.subheader("9. Croqui")
    uploaded = st.file_uploader("Envie a imagem do croqui", type=["png", "jpg", "jpeg"])

    if uploaded:
        st.image(uploaded, caption="Croqui enviado", use_container_width=True)
        st.session_state.croqui_bytes = uploaded.getvalue()

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Continuar") and st.session_state.get("croqui_bytes"):
            next_step()
            st.rerun()

elif step == 10:
    st.subheader("10. Gerar PDF")

    data = OrcamentoData(
        cliente=st.session_state.get("cliente", ""),
        modelo=st.session_state.get("modelo", ""),
        corpo_busto=st.session_state.get("corpo_busto", ""),
        saia=st.session_state.get("saia", ""),
        cauda=st.session_state.get("cauda", ""),
        tecido=st.session_state.get("tecido", ""),
        valor_venda=st.session_state.get("valor_venda", ""),
        valor_primeiro_aluguel=st.session_state.get("valor_primeiro_aluguel", ""),
    )

    st.write("Confira os dados antes de gerar:")
    st.json(
        {
            "cliente": data.cliente,
            "modelo": data.modelo,
            "corpo_busto": data.corpo_busto,
            "saia": data.saia,
            "cauda": data.cauda,
            "tecido": data.tecido,
            "valor_venda": brl(data.valor_venda),
            "valor_primeiro_aluguel": brl(data.valor_primeiro_aluguel),
        }
    )

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Voltar"):
            prev_step()
            st.rerun()

    with col2:
        if st.button("Gerar orçamento em PDF"):
            template_path = Path(TEMPLATE_PDF)

            if not template_path.exists():
                st.error(f"Não encontrei o arquivo modelo '{TEMPLATE_PDF}' na mesma pasta do app.")
            else:
                try:
                    overlay_page_2 = create_overlay_page_2(data)
                    overlay_page_3 = create_overlay_page_3(st.session_state.get("croqui_bytes"))

                    final_pdf = merge_with_template(
                        str(template_path),
                        overlay_page_2,
                        overlay_page_3,
                    )

                    st.success("PDF gerado com sucesso.")
                    st.download_button(
                        label="Baixar PDF",
                        data=final_pdf,
                        file_name=OUTPUT_NAME,
                        mime="application/pdf",
                    )
                except Exception as e:
                    st.error(f"Erro ao gerar o PDF: {e}")


st.markdown("---")
st.markdown(
    "**Como rodar no VSCode**  \n"
    "1. Salve este arquivo como `app_orcamento_casa_amore.py`.  \n"
    "2. Coloque o PDF modelo na mesma pasta.  \n"
    "3. Instale: `pip install streamlit pypdf reportlab pillow`  \n"
    "4. Rode: `streamlit run app_orcamento_casa_amore.py`"
)
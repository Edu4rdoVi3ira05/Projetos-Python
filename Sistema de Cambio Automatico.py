"""
Sistema de Câmbio em Tempo Real
Ordem: 1) Variáveis  2) Parte interativa  3) Parte funcional (back end)  4) Parte gráfica

Dependência: pip install requests
"""

import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import ttk

import requests

# =====================================================================
# ETAPA 1: VARIÁVEIS
# =====================================================================

# ---------- Configurações ----------
URL_API = "https://economia.awesomeapi.com.br/json/last/"
INTERVALO_ATUALIZACAO = 10  # segundos entre cada consulta (não use menos de 5)
TIMEOUT_REQUISICAO = 5      # segundos de espera máxima pela API

# Moedas disponíveis: código -> nome
MOEDAS = {
    "BRL": "Real Brasileiro",
    "USD": "Dólar Americano",
    "EUR": "Euro",
    "GBP": "Libra Esterlina",
    "ARS": "Peso Argentino",
    "JPY": "Iene Japonês",
    "BTC": "Bitcoin",
}

# ---------- Estado do programa ----------
moeda_origem = "USD"
moeda_destino = "BRL"
valor = 1.0
cotacao_atual = None        # preenchida pela API
ultima_atualizacao = None   # horário da última consulta bem-sucedida
erro_atual = None           # mensagem de erro da última consulta, se houver
rodando = True              # controla o loop de atualização

# Evento usado para forçar uma consulta imediata (ex.: ao trocar de moeda)
evento_atualizar = threading.Event()


# =====================================================================
# ETAPA 2: PARTE INTERATIVA COM O USUÁRIO (validação das entradas)
# =====================================================================

def validar_moeda(codigo):
    """Retorna o código em maiúsculas se for válido, senão None."""
    codigo = codigo.strip().upper()
    return codigo if codigo in MOEDAS else None


def validar_valor(texto):
    """
    Converte o texto digitado em número positivo.
    Aceita '10,50' e '10.50'. Retorna None se for inválido.
    """
    try:
        numero = float(texto.strip().replace(",", "."))
    except ValueError:
        return None
    return numero if numero > 0 else None


def formatar_numero(numero, casas=2):
    """Formata no padrão brasileiro: 1.234,56"""
    texto = f"{numero:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


# =====================================================================
# ETAPA 3: PARTE FUNCIONAL (BACK END)
# =====================================================================

def buscar_cotacao(origem, destino):
    """
    Consulta a API e devolve (cotacao, erro).
    Em caso de sucesso: (float, None). Em caso de falha: (None, 'mensagem').
    """
    if origem == destino:
        return 1.0, None

    par = f"{origem}-{destino}"
    chave = f"{origem}{destino}"
    try:
        resposta = requests.get(URL_API + par, timeout=TIMEOUT_REQUISICAO)
        if resposta.status_code == 404:
            return None, "Par de moedas indisponível na API"
        resposta.raise_for_status()
        dados = resposta.json()
        return float(dados[chave]["bid"]), None
    except requests.ConnectionError:
        return None, "Sem conexão com a internet"
    except requests.Timeout:
        return None, "A API demorou para responder"
    except (requests.RequestException, KeyError, ValueError):
        return None, "Erro ao consultar a cotação"


def converter(quantia, cotacao):
    return quantia * cotacao


def atualizar_em_tempo_real():
    """Roda em segundo plano, consultando a API a cada intervalo."""
    global cotacao_atual, ultima_atualizacao, erro_atual

    while rodando:
        # Guarda o par usado, para descartar o resultado se o usuário trocar no meio
        origem, destino = moeda_origem, moeda_destino
        nova, erro = buscar_cotacao(origem, destino)

        if (origem, destino) == (moeda_origem, moeda_destino):
            if nova is not None:
                cotacao_atual = nova
                ultima_atualizacao = datetime.now().strftime("%H:%M:%S")
                erro_atual = None
            else:
                erro_atual = erro

        # Espera o intervalo, ou acorda antes se o usuário pedir atualização
        evento_atualizar.wait(timeout=INTERVALO_ATUALIZACAO)
        evento_atualizar.clear()


def iniciar_atualizacao():
    thread = threading.Thread(target=atualizar_em_tempo_real, daemon=True)
    thread.start()


def trocar_par(origem, destino):
    """Muda o par de moedas e força uma nova consulta imediata."""
    global moeda_origem, moeda_destino, cotacao_atual, erro_atual
    if (origem, destino) != (moeda_origem, moeda_destino):
        moeda_origem, moeda_destino = origem, destino
        cotacao_atual = None  # evita mostrar a cotação do par anterior
        erro_atual = None
        evento_atualizar.set()


# =====================================================================
# ETAPA 4: PARTE GRÁFICA (Tkinter)
# =====================================================================

class AppCambio:
    def __init__(self, janela):
        global valor
        self.janela = janela
        janela.title("Sistema de Câmbio em Tempo Real")
        janela.geometry("420x400")
        janela.resizable(False, False)

        quadro = ttk.Frame(janela, padding=20)
        quadro.pack(fill="both", expand=True)

        opcoes = [f"{cod} - {nome}" for cod, nome in MOEDAS.items()]

        ttk.Label(quadro, text="De:").pack(anchor="w")
        self.combo_origem = ttk.Combobox(quadro, values=opcoes, state="readonly")
        self.combo_origem.set(f"{moeda_origem} - {MOEDAS[moeda_origem]}")
        self.combo_origem.pack(fill="x", pady=(0, 8))

        ttk.Button(quadro, text="⇅ Inverter moedas",
                   command=self.inverter).pack(pady=(0, 8))

        ttk.Label(quadro, text="Para:").pack(anchor="w")
        self.combo_destino = ttk.Combobox(quadro, values=opcoes, state="readonly")
        self.combo_destino.set(f"{moeda_destino} - {MOEDAS[moeda_destino]}")
        self.combo_destino.pack(fill="x", pady=(0, 8))

        ttk.Label(quadro, text="Valor:").pack(anchor="w")
        self.entrada_valor = ttk.Entry(quadro)
        self.entrada_valor.insert(0, "1")
        self.entrada_valor.pack(fill="x", pady=(0, 15))

        self.label_resultado = ttk.Label(
            quadro, text="Aguardando...", font=("Arial", 18, "bold"))
        self.label_resultado.pack(pady=(5, 5))

        self.label_info = ttk.Label(quadro, text="", foreground="gray")
        self.label_info.pack()

        self.label_erro = ttk.Label(quadro, text="", foreground="red")
        self.label_erro.pack(pady=(5, 0))

        self.atualizar_tela()

    def inverter(self):
        origem = self.combo_origem.get()
        self.combo_origem.set(self.combo_destino.get())
        self.combo_destino.set(origem)

    def atualizar_tela(self):
        """Lê as entradas, atualiza o estado e redesenha. Repete a cada 1 segundo."""
        global valor

        origem = validar_moeda(self.combo_origem.get().split(" - ")[0])
        destino = validar_moeda(self.combo_destino.get().split(" - ")[0])
        if origem and destino:
            trocar_par(origem, destino)

        novo_valor = validar_valor(self.entrada_valor.get())
        if novo_valor is None:
            self.label_resultado.config(text="Valor inválido")
            self.label_info.config(text="Digite um número maior que zero")
        else:
            valor = novo_valor
            if cotacao_atual is not None:
                total = converter(valor, cotacao_atual)
                casas = 8 if moeda_destino == "BTC" else 2
                self.label_resultado.config(
                    text=f"{formatar_numero(total, casas)} {moeda_destino}")
                self.label_info.config(
                    text=f"Cotação: {formatar_numero(cotacao_atual, 4)} | "
                         f"Atualizado às {ultima_atualizacao}")
            else:
                self.label_resultado.config(text="Buscando cotação...")
                self.label_info.config(text="")

        self.label_erro.config(text=erro_atual or "")
        self.janela.after(1000, self.atualizar_tela)


def main():
    global rodando
    iniciar_atualizacao()
    janela = tk.Tk()
    AppCambio(janela)
    janela.mainloop()
    rodando = False
    evento_atualizar.set()  # acorda a thread para ela encerrar


if __name__ == "__main__":
    main()

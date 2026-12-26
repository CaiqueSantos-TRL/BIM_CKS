# BIM_CKS — PoluxBIM para Autodesk Revit (pyRevit)

Repositório oficial de automação BIM (**PoluxBIM**) para **Autodesk Revit** (homologado no **Revit 2026**) utilizando **pyRevit**.

Inclui tanto a extensão pronta (`PoluxBIM.extension`) quanto o **instalador automatizado completo** que baixa, instala e vincula o **pyRevit** ao Revit em qualquer outro computador Windows — mesmo em máquinas recém-formatadas que ainda não possuam `pyRevit`, `Python` ou `Git`.

---

## Funcionalidades Incluídas

### Aba `PoluxBIM` → Painel `Documentacao` → Botão `Cotar Laje`
Ferramenta de documentação em planta (`ViewPlan`) para cotagem automática de perímetros de lajes (`Floor`):

- **Seleção Múltipla em Lote:** Aceita lajes pré-selecionadas na vista ou abre seleção múltipla interativa (`PickObjects` com filtro exclusivo para `OST_Floors`).
- **Janela Única Rápida (WPF):** Interface compacta (`ui.xaml`) integrada ao tema claro/escuro do Revit, com suporte à tecla `Enter` direto no botão **Aplicar**.
- **Memória Persistente:** Salva automaticamente os últimos estilos de cota linear e radial escolhidos e a distância de afastamento (`last_linear_dim`, `last_radial_dim`, `last_offset`) via `pyrevit.script.get_config()`.
- **Geometria e Validação Externa:**
  - **Arestas Retas (`Line` — Ortogonais e Inclinadas):** Cria cotas alinhadas paralelas à aresta, validando o vetor normal externo via `Face.Project` para garantir que a linha de cota fique sempre **fora** da laje.
  - **Arestas Curvas (`Arc`):** Cria cotas radiais (`RadialDimension.Create` no Revit 2025/2026) aplicando automaticamente o estilo radial escolhido.
  - **Transação Única e Tolerância a Falhas:** Executa todo o lote em uma única `Transaction` (`Cotar Perímetro de Lajes`), isolando erros pontuais por aresta e por elemento.

---

## Como Instalar em Outro PC

### Pré-requisitos
- **Windows 10 ou Windows 11 (64-bit)**
- **Autodesk Revit** instalado (Revit 2026 / 2025 ou compatível com pyRevit v7.2+)
- Conexão com a internet *(necessária apenas caso o pyRevit ainda não esteja instalado no computador)*

---

### Opção 1 — Instalação Automática com 2 Cliques (Recomendado)

Ideal para qualquer computador novo (não exige `Git` nem `pyRevit` instalado previamente):

1. Na página deste repositório no GitHub, clique no botão verde **`<> Code`** → **`Download ZIP`**.
2. **Extraia** todo o conteúdo do arquivo `.zip` em qualquer pasta (ex.: `Downloads\BIM_CKS`).
3. Feche o Revit (caso o pyRevit ainda não esteja instalado naquele PC) e dê **duplo clique** em:
   ```text
   Instalar_PoluxBIM.bat
   ```
4. O instalador fará tudo sozinho:
   - Verifica se o **pyRevit** está instalado; se não estiver, baixa o instalador oficial assinado mais recente no GitHub Releases (validando o hash `SHA-256`) e instala em modo silencioso;
   - Vincula o clone `master` do pyRevit ao **Revit 2026** (e demais versões instaladas) gerando o manifesto `pyRevit.addin`;
   - Copia `PoluxBIM.extension` para `%AppData%\pyRevit\Extensions\PoluxBIM.extension` e registra o caminho no `pyRevit_config.ini`.
5. Abra o **Autodesk Revit** (ou clique em **pyRevit → Reload**) e utilize a aba **PoluxBIM**!

> **Dica:** Se o outro PC já tiver o pyRevit instalado e você quiser apenas atualizar rapidamente os arquivos do botão sem fechar o Revit, dê duplo clique em **`Atualizar_PoluxBIM.bat`** e depois clique em **pyRevit → Reload** dentro do Revit.

---

### Opção 2 — Via Terminal PowerShell

Dentro da pasta extraída ou clonada, execute no PowerShell:

```powershell
# Instalação completa (pyRevit + vínculo Revit + extensão PoluxBIM)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install.ps1

# Atualizar somente a extensão PoluxBIM (pula verificação/download do pyRevit)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install.ps1 -SkipPyRevitInstall

# Forçar reinstalação/atualização para a última release do pyRevit fechando o Revit
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install.ps1 -ForcePyRevitInstall -CloseRevit
```

Para remover apenas a extensão `PoluxBIM`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\uninstall.ps1
```

---

### Opção 3 — Modo Desenvolvedor (Sincronizado via Git)

Se o computador possuir **Git** e **pyRevit** instalados, você pode clonar o repositório e apontar o pyRevit diretamente para a pasta clonada (assim todo `git pull` atualiza o plugin imediatamente):

```powershell
git clone https://github.com/CaiqueSantos-TRL/BIM_CKS.git C:\BIM_CKS
pyrevit extensions paths add "C:\BIM_CKS"
```

---

## Como Usar o Botão "Cotar Laje" no Revit

1. Abra uma **vista de planta** (`ViewPlan`, planta de piso ou estrutural) no Revit.
2. *(Opcional)* Pré-selecione uma ou mais lajes (`Floor`) na vista.
3. Na faixa de opções (Ribbon), acesse **PoluxBIM** → painel **Documentacao** → **Cotar Laje**.
4. Caso nenhuma laje estivesse pré-selecionada, clique nas lajes desejadas e pressione **Concluir** (`Finish`) na barra de opções superior do Revit.
5. Na janela **Cotar Laje**:
   - Confira a contagem de lajes selecionadas;
   - Escolha o **Estilo de Cota Linear**, o **Estilo de Cota Radial** e o **Afastamento / Offset (m)** (padrão `0.50`);
   - Pressione **`Enter`** ou clique em **Aplicar** (suas escolhas ficam salvas automaticamente para as próximas execuções).

---

## Estrutura do Repositório

```text
BIM_CKS/
├── Instalar_PoluxBIM.bat               # Instalador completo com 2 cliques (pyRevit + PoluxBIM)
├── Atualizar_PoluxBIM.bat              # Atualizador rápido apenas da extensão PoluxBIM
├── README.md                           # Documentação completa de instalação e uso
├── .gitignore
├── scripts/
│   ├── install.ps1                     # Script PowerShell de automação e deploy completo
│   └── uninstall.ps1                   # Script PowerShell para remoção limpa da extensão
└── PoluxBIM.extension/
    ├── extension.json                  # Metadados da UIExtension para o pyRevit
    └── PoluxBIM.tab/
        └── Documentacao.panel/
            └── CotarLaje.pushbutton/
                ├── bundle.yaml         # Título, autor e tooltip em português
                ├── icon.png            # Ícone 96x96 do botão na Ribbon
                ├── script.py           # Lógica principal compatível com Revit 2026
                └── ui.xaml             # Interface única WPF com suporte a temas
```

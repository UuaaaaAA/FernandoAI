# Fernando AI v0.5.1

[English README](README.md)

Assistente de desktop para Windows com modelos de linguagem e visão executados localmente através do [Ollama](https://ollama.com/). O programa permite conversar, trabalhar com ficheiros numa pasta selecionada e analisar capturas de ecrã com autorização explícita.

## Requisitos

- Windows com Python 3.10 ou superior.
- Ollama instalado e em execução em `127.0.0.1:11434`.
- Modelos sugeridos: `qwen2.5:3b` (conversa e ferramentas) e `qwen3-vl:2b` (visão).
- Biblioteca Pillow para carregar e redimensionar imagens.

## Instalação

1. Extrair os ficheiros para uma pasta local.
2. Instalar o Ollama e descarregar os modelos:

   ```powershell
   ollama pull qwen2.5:3b
   ollama pull qwen3-vl:2b
   py -3 -m pip install pillow
   ```

3. Executar `INICIAR_WINDOWS.bat` ou `py -3 app.py`.

## Funcionalidades

- **Conversar:** diálogo local sem ferramentas de execução.
- **Executar:** consulta e edição de ficheiros dentro da pasta escolhida; operações sensíveis requerem autorização.
- **Memória local:** histórico e notas de projetos mantidos no próprio computador.
- **Visão local:** captura e análise de imagem mediante consentimento. As imagens são reduzidas a 768 px no lado maior e analisadas pelo Ollama local com contexto de 8192 tokens.
- **Observação:** consulta dos títulos de janelas abertas apenas com autorização.

## Segurança e privacidade

- Não são necessárias chaves API para utilizar os modelos locais sugeridos.
- A aplicação comunica com o serviço Ollama em `127.0.0.1:11434`. A análise visual não envia imagens para uma API remota por iniciativa deste programa.
- Conversas, nomes de pastas, capturas de ecrã e notas podem conter dados sensíveis. O estado local é guardado em `%LOCALAPPDATA%\FernandoAI\state.json` (ou na pasta de estado equivalente do sistema). As capturas ficam na subpasta `capturas` da pasta de trabalho autorizada.
- **Nunca publicar** `state.json`, capturas, dados pessoais, ficheiros `.env`, credenciais, tokens ou outras informações privadas. O `.gitignore` incluído ajuda a evitar inclusões acidentais, mas não substitui uma revisão antes de publicar.
- A ferramenta de execução de comandos exige autorização e pode afetar ficheiros fora da pasta de trabalho. Confirmar sempre os comandos antes de os aprovar.
- A funcionalidade `open_url` pode abrir um endereço externo no navegador, apenas mediante autorização.

## Testes

```powershell
py -3 -m unittest -v test_safety.py
```

Os testes verificam regras de acesso a ficheiros, aprovações e comportamento simulado da ligação ao Ollama. A análise visual real depende do modelo instalado e do hardware disponível.

## Limitações

- A análise de imagens pode demorar em computadores com recursos limitados.
- A captura de ecrã não executa cliques nem controlo do teclado ou rato.
- O botão de paragem pode não interromper imediatamente uma chamada já iniciada ao modelo local.
- Este projeto deve ser revisto e testado no Windows antes de qualquer publicação pública ou distribuição.

## Contribuir e publicar

- Ver `CONTRIBUTING.md` para as orientações a contribuidores.
- Ver `SECURITY.md` antes de partilhar código, capturas ou relatórios de erros.
- Ver `PUBLICATION_CHECKLIST.md` antes de tornar o repositório público.
- **Licença:** MIT. Ver `LICENSE`. Direitos de autor identificados como `UuaaaaAA`.

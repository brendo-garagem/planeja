# Login com Google (Firebase)

O login é **opcional**: o app funciona sem conta. Não há servidor nosso; o login
usa o **Firebase Authentication** (plano gratuito Spark).

## Onde está configurado

| O quê | Onde |
|---|---|
| Projeto Firebase | `planeja-2e15f`, na conta Google pessoal do Brendo |
| Login com Google | Firebase → Authentication → Método de login → Google (ativado) |
| Cliente OAuth "Planejá Linux" | Google Cloud → Google Auth Platform → Clientes (tipo **App para computador**) |
| Público do OAuth | Externo, **Em produção** (escopos básicos: `openid`, `email`, `profile`) |
| Valores usados pelo app | `planeja/config.py` e `planeja/oauth_client.json` (fora do Git) |

## Como o login funciona

1. A pessoa clica em **Continuar com o Google** (boas-vindas) ou **Entrar com o
   Google** (Preferências → Conta).
2. O app abre o navegador na página do Google (OAuth para apps de desktop + PKCE).
3. O Google devolve a pessoa para `http://127.0.0.1:<porta livre>/callback`, que é o
   próprio app esperando no computador. O parâmetro `state` confere que é a mesma
   tentativa.
4. O app troca o código pelo `id_token` do Google e o entrega ao Firebase
   (`accounts:signInWithIdp`), que devolve a sessão do Firebase.
5. A sessão vai para o chaveiro do GNOME. Sem chaveiro, por exemplo num Snap sem a
   permissão `password-manager-service`, ela vai para um arquivo que só o usuário lê.
   A renovação usa `securetoken.googleapis.com`.

**Sair da conta** apaga a sessão do computador. Para tirar o acesso do Planejá à conta
Google, a pessoa usa https://myaccount.google.com/permissions.

## Sobre as chaves

- A **chave de API do Firebase** fica em `planeja/config.py`. Ela é pública por
  natureza: identifica o projeto, e quem protege os dados são as **regras de
  segurança do Firebase**.
- O **ID e o segredo do cliente "App para computador"** ficam em
  `planeja/oauth_client.json`, **fora do Git**. O modelo está em
  `planeja/oauth_client.example.json`. O Google documenta que esse segredo não é
  confidencial em apps instalados, mas o GitHub barra o envio quando encontra esse
  formato num repositório público e avisa o Google, que pode desativar a credencial.
  Sem o arquivo, o app funciona normalmente e só esconde o login.
- **Para recriar o arquivo em outro computador:** Google Cloud → Google Auth Platform
  → Clientes → "Planejá Linux". O segredo só aparece na criação. Se ele se perder,
  crie um segredo novo no mesmo cliente e atualize o arquivo.
- **Builds da loja:** o Snap precisa ser compilado a partir de uma pasta que tenha o
  `oauth_client.json` (por exemplo `snapcraft pack` neste computador). Um build feito
  direto do GitHub sai sem login.
- **Nunca** coloque no app nem no GitHub chaves de conta de serviço (service account),
  senhas ou tokens de pessoas.

## Próximo passo: sincronização

Hoje a conta só identifica a pessoa, e o app diz isso na tela. Para sincronizar:
1. Ativar o **Cloud Firestore** no projeto (modo de produção, região `southamerica-east1`).
2. Escrever as regras: cada pessoa só lê e grava em `users/{uid}/...` com o próprio `uid`.
3. Ensinar o app a enviar e receber os blocos e as atividades (local primeiro, sincroniza quando estiver online).
4. Atualizar a página da loja (a frase "Tudo fica no seu computador") e publicar uma
   política de privacidade, exigida pela LGPD quando os dados ficam num servidor.

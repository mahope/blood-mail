# Making a client id

Google and Microsoft want to know which program asks for your mail. They know it by a *client id*. There is none in this program, because it is open
source, so you make one that is yours. It costs nothing, is done once for each of the two, and works for all your accounts there.

**A client id is no password, but keep it to yourself**: it is limited to you, and is not to be put in a picture or a bug report. The secret that Google gives with it is saved here as a password is
([how](adr/0012-provider-sign-in.md)).

## Google

1. Open <https://console.cloud.google.com/> and make a new project. The name does not matter.
2. Go to **Google Auth Platform** and choose **Get started**. Give the app a name and your address, choose **External** under
   *Audience*, give your address again, and agree to the terms.
3. Go to **Audience** and choose **Publish app**, so that it says **In production**. Do not leave it in *Testing*: there Google ends each
   sign-in after **seven days**, and you have to sign in again every week. You do not have to send it for verification.
   If the button is grey, Google first wants two addresses on the **Branding** page: this repository as the home page and its
   [PRIVACY.md](../PRIVACY.md) as the privacy policy, with `github.com` as an authorised domain.
4. Go to **Clients**, choose **Create client**, and **Desktop app** as the type. Copy the client id and the client secret before
   you close the window, because the secret is only shown then.

**What the warning means.** Google says that it has not verified the app. That is right: the app is the project that you have just made, and
nobody at Google has looked at it. Check that the name is the one you gave it, choose **Advanced**, and go on. Google asks for access to
read, write, send and delete all your mail, because its IMAP has no smaller one. Never go past that warning for a client id that somebody else has given you.
A project can have at most 100 users who came past the warning.

## Microsoft

For Outlook.com, Microsoft 365 and mail from work or school.

1. Open <https://entra.microsoft.com/> and go to **App registrations** and **New registration**. This takes an account with a directory, such as one from work or
   from Azure.
2. Under *Supported account types*, choose accounts in **any organizational directory and personal Microsoft accounts**.
3. Under *Redirect URI*, choose **Public client/native** and write `http://localhost`, without a port.
4. Under **API permissions**, add `IMAP.AccessAsUser.All`, `SMTP.Send` and `offline_access`, all of them *delegated*. `User.Read` is there from the beginning, and is not used.
5. Copy the **Application (client) ID**. There is no secret.

**If it does not let you in:** with an account from an organisation, an administrator often has to allow the program first. With Outlook.com, access for other programs
(IMAP) is off until you turn it on in its settings. An organisation can also turn off sending over SMTP. Then add the account with "Only read".

## Giving it to the program

**In the window**: choose "Add an account", write your address, and choose "Sign in with a browser". The first time there is a field for the client id, and for Google one for its secret.
Paste them there and go on. A browser opens, and the program goes on when you have said yes in it. The next account there is not asked for a client id.

**On the command line**:

```sh
build/mail provider set google --client-id ID       # asks for the secret
build/mail provider set microsoft --client-id ID    # has none
build/mail provider list                            # what is set
```

**To use another one**, run `provider set` again, and then sign in again with each account there. What was signed in with the old one is worth nothing with the new.
The window asks for another by itself when the provider does not accept the one that is here.

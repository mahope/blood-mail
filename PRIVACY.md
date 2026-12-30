# Privacy

Blood Mail runs on your own computer. There is no Blood Mail account and no Blood Mail server. We who make it get nothing: not your mail, not your
addresses, not how you use it, and no reports of errors. There are no advertisements and no measuring.

## What stays on your computer

Your mail, your drafts, your list of people and the log of what agents did are in a store in your own user folder. The store is not encrypted, but its files are closed
to other users of the computer. Passwords, and what you get when you sign in with a browser, are encrypted in files of their own.
[README](README.md) says where they are. The mail follows the server: what is gone there is removed here too. Removing an account removes its mail from
the store, and its passwords, but not the lines in the log, which hold no addresses, subjects or text. **That can be the only copy**: all the mail of an account
without a server, such as mail that you imported, and otherwise sent mail and changes that the server has not got yet, drafts, signatures that no other account uses, what is snoozed, reminders and the settings of the account. What is left of its text in the file is cleared away a little later,
when there is room for that, and not with more than about 1 GB of mail. The program says so until it is done. Backups that you made still have its mail, and so have the copies that
an update made beside the store. Most of those go after about seven days, but on Android they stay until you clear the app's data or uninstall the app
([which, and for how long](docs/adr/0026-what-a-removed-account-leaves.md#what-still-has-the-account)). A file that you save or open from a message is
put in your folder for downloads, or where you say, and stays there until you remove it.

## Who the program talks to

| Who | What for | What they get |
|---|---|---|
| The mail servers of the accounts you add | Fetching, changing and sending mail | What a mail program has to send: your sign-in, your changes and the messages you send |
| Cloudflare, when you add an account in the app, let one there send that only read before, or run `mail account servers`. Not for an address whose servers the program knows, such as one at gmail.com | Finding the servers of your address, before any password is written | The part of the address after the "@", the name of another server if the domain points to one, and your internet address. Never the whole address |
| The domain of your address, and another server if it points to one, when Cloudflare gives no answer or one that does not say enough | The same, from a file with settings that some domains have | Your internet address, as with every page you visit |
| Google, if you sign in to an account there with a browser | Letting you in, and renewing that while the account is here | Your address, the client id and secret that you made, and what Google gave the program when you signed in |
| A server between your devices, only if you make an account there or sign in to one. You can run it yourself | Keeping the mail accounts that you choose, and your signatures, the same on your devices. It is asked every five minutes, until you sign out | The name you chose there, a proof of your password and not the password, the keys of your devices, your internet address, and what you share, encrypted. It can see how many pieces that is, how large they are and when they change, and it cannot read them. Never mail, and never a password for mail |
| The servers that the pictures in a signature are on, when you keep one with pictures, or one comes from another of your devices | Fetching the pictures, once on each device | Your internet address, as with every page you visit |
| The server that a newsletter names, only when you have said yes to leaving that list | One request that asks to take you off it | What the address in the message says, which is often who you are, that you read it, when, and your internet address |
| GitHub, only the programs in our releases | Asking for a new version, and fetching it. The app and a daemon ask once a day, and `mail update auto off` stops that | The name of this program, the version and system of what it fetches, and your internet address, as with every page you visit |

Pictures in the mail you read are not fetched. A link is opened in your browser, or on Linux copied, when you choose it.

## Agents

An agent is another program that you let in. It sees only the accounts you open to it, and you can stop it at any time. What it reads can be sent to whoever
runs that agent, and their rules decide what happens there. A new agent has no access before you give it.

This holds for programs that use the token you gave them. A program that runs as you, and can run commands or read your files, is not held back by it: to your
computer it is you.

## Mail from Google

With your consent the program can read, write, send and delete the mail in your Google account, because the IMAP access that Google offers has no smaller part. It uses that only for what you
or an agent you let in asks for. The use of what comes from the Google APIs follows the
[Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including the Limited Use requirements. We never get any of it.
You can take the access back at <https://myaccount.google.com/permissions>.

## Questions

Ask in an [issue](https://github.com/mahope/blood-mail/issues), without anything private in it.

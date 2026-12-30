#!/usr/bin/env python3
"""Invented mail that is made as mail programs and senders of newsletters make it. Used to compare how a message looks here and in a browser.

Usage: mails.py OUT. For each it writes NAME.eml, which is what the program gets, and NAME.html, which is what a browser gets.
"""
import base64
import os
import struct
import sys
import zlib

import harder


def png(w, h, dot):
    rows = b"".join(b"\0" + b"".join(bytes(dot(x / w, y / h)) for x in range(w)) for y in range(h))
    part = lambda kind, b: struct.pack(">I", len(b)) + kind + b + struct.pack(">I", zlib.crc32(kind + b))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows, 9)) + part(b"IEND", b"")


LOGO = png(280, 80, lambda x, y: (20, 90, 160) if (x - 0.14) ** 2 * 12 + (y - 0.5) ** 2 < 0.12 or (0.32 < x < 0.95 and 0.35 < y < 0.65) else (255, 255, 255))
PHOTO = png(400, 250, lambda x, y: (int(120 + 90 * y), int(170 + 40 * (1 - y)), int(210 - 120 * y)) if y < 0.6 + 0.08 * (x * 6 % 1) else (40, 80, 100))
PIXEL = "https://img.example.com"

NEWS = f"""<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head><!--[if gte mso 15]><xml><o:OfficeDocumentSettings><o:AllowPNG/><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml><![endif]-->
<meta http-equiv="Content-Type" content="text/html; charset=utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Harbour News</title>
<style type="text/css">
p{{margin:10px 0;padding:0;}} table{{border-collapse:collapse;}} h1,h2,h3,h4{{display:block;margin:0;padding:0;}} img,a img{{border:0;height:auto;outline:none;text-decoration:none;}}
body,#bodyTable,#bodyCell{{height:100%;margin:0;padding:0;width:100%;}} #bodyCell{{padding:10px;}} .templateContainer{{max-width:600px !important;}}
body,#bodyTable{{background-color:#FAFAFA;}} #bodyCell{{border-top:0;}}
h1{{color:#202020;font-family:Helvetica;font-size:26px;font-weight:bold;line-height:125%;text-align:left;}} h2{{color:#202020;font-family:Helvetica;font-size:22px;line-height:125%;}}
.mcnTextContent{{word-break:break-word;}} .mcnTextContent,.mcnTextContent p{{color:#202020;font-family:Helvetica;font-size:16px;line-height:150%;text-align:left;}}
#templatePreheader{{background-color:#FAFAFA;padding-top:9px;padding-bottom:9px;}} #templatePreheader .mcnTextContent{{color:#656565;font-size:12px;}}
#templateFooter{{padding-top:9px;}} #templateFooter .mcnTextContent,#templateFooter .mcnTextContent p{{color:#656565;font-size:12px;text-align:center;}}
@media only screen and (max-width:480px){{ .columnWrapper{{max-width:100% !important;width:100% !important;}} h1{{font-size:22px !important;}} }}
</style></head>
<body style="height:100%;margin:0;padding:0;width:100%;background-color:#FAFAFA;"><span class="mcnPreviewText" style="display:none;font-size:0px;line-height:0px;max-height:0px;max-width:0px;opacity:0;overflow:hidden;visibility:hidden;">What happens at the harbour this week</span>
<center><table align="center" border="0" cellpadding="0" cellspacing="0" height="100%" width="100%" id="bodyTable"><tr><td align="center" valign="top" id="bodyCell">
<!--[if (gte mso 9)|(IE)]><table align="center" border="0" cellspacing="0" cellpadding="0" width="600"><tr><td><![endif]-->
<table border="0" cellpadding="0" cellspacing="0" width="100%" class="templateContainer">
<tr><td valign="top" id="templatePreheader"><table border="0" cellpadding="0" cellspacing="0" width="100%"><tbody><tr><td valign="top" style="padding-top:9px;"><table align="left" border="0" cellpadding="0" cellspacing="0" style="max-width:100%;min-width:100%;" width="100%" class="mcnTextContentContainer"><tbody><tr><td valign="top" class="mcnTextContent" style="padding:0px 18px 9px;text-align:center;"><a href="https://news.example.com/view" target="_blank" style="color:#656565;">View this email in your browser</a></td></tr></tbody></table></td></tr></tbody></table></td></tr>
<tr><td valign="top" style="background-color:#FFFFFF;padding-top:9px;"><table border="0" cellpadding="0" cellspacing="0" width="100%"><tr><td valign="top" style="padding:9px"><table align="left" width="100%" border="0" cellpadding="0" cellspacing="0"><tr><td valign="top" style="padding:0 9px;text-align:center;"><img align="center" alt="Harbour News" src="{PIXEL}/logo.png" width="196" style="max-width:392px;padding-bottom:0;display:inline !important;vertical-align:bottom;"></td></tr></table></td></tr></table></td></tr>
<tr><td valign="top" style="background-color:#FFFFFF;border-bottom:2px solid #EAEAEA;padding-bottom:9px;">
<table border="0" cellpadding="0" cellspacing="0" width="100%"><tr><td style="padding:9px"><img alt="" src="{PIXEL}/hero.jpg" width="564" style="max-width:1200px;padding-bottom:0;display:inline;vertical-align:bottom;"></td></tr></table>
<table border="0" cellpadding="0" cellspacing="0" width="100%"><tr><td valign="top" class="mcnTextContent" style="padding:0 18px 9px;"><h1>The new pier opens on Friday</h1><p>Hi Ida,</p><p>After two years of work the new pier is ready. Come by from <strong>10 am</strong>, when the first boats go out, and have a cup of coffee with us. You can read more about <a href="https://news.example.com/pier" style="color:#007C89;font-weight:normal;text-decoration:underline;">the programme of the day</a> on our page.</p></td></tr></table>
<table border="0" cellpadding="0" cellspacing="0" width="100%" style="min-width:100%;"><tbody><tr><td style="padding-top:0;padding-right:18px;padding-bottom:18px;padding-left:18px;" valign="top" align="center"><table border="0" cellpadding="0" cellspacing="0" style="border-collapse:separate !important;border-radius:4px;background-color:#007C89;"><tbody><tr><td align="center" valign="middle" style="font-family:Arial;font-size:16px;padding:18px;"><a title="Save my place" href="https://news.example.com/book" style="font-weight:bold;letter-spacing:normal;line-height:100%;text-align:center;text-decoration:none;color:#FFFFFF;display:block;">Save my place</a></td></tr></tbody></table></td></tr></tbody></table>
<table border="0" cellpadding="0" cellspacing="0" width="100%" style="min-width:100%;"><tr><td style="min-width:100%;padding:18px;"><table width="100%" border="0" cellspacing="0" cellpadding="0" style="min-width:100%;border-top:2px solid #EAEAEA;"><tr><td><span></span></td></tr></table></td></tr></table>
<!--[if mso]><table align="left" border="0" cellspacing="0" cellpadding="0" width="600"><tr><td valign="top" width="300"><![endif]-->
<table align="left" border="0" cellpadding="0" cellspacing="0" width="300" class="columnWrapper"><tr><td valign="top" style="padding:0 18px 9px;"><img src="{PIXEL}/a.jpg" width="264" height="165" alt="Boats"><div class="mcnTextContent"><h2 style="font-size:18px;">Boats for hire</h2>Small boats are for hire from May. Bring your own life jacket.</div></td></tr></table>
<!--[if mso]></td><td valign="top" width="300"><![endif]-->
<table align="left" border="0" cellpadding="0" cellspacing="0" width="300" class="columnWrapper"><tr><td valign="top" style="padding:0 18px 9px;"><img src="{PIXEL}/b.jpg" width="264" height="165" alt="Fish"><div class="mcnTextContent"><h2 style="font-size:18px;">Fresh fish</h2>The market is open every Saturday from 8 am until noon.</div></td></tr></table>
<!--[if mso]></td></tr></table><![endif]--></td></tr>
<tr><td valign="top" id="templateFooter"><table border="0" cellpadding="0" cellspacing="0" width="100%"><tr><td align="center" style="padding:9px;"><table align="center" border="0" cellpadding="0" cellspacing="0"><tr><td style="padding-right:10px"><a href="https://a.example.com"><img src="{PIXEL}/f.png" width="24" height="24" style="display:block;" alt="F"></a></td><td><a href="https://b.example.com"><img src="{PIXEL}/i.png" width="24" height="24" style="display:block;" alt="I"></a></td></tr></table></td></tr><tr><td valign="top" class="mcnTextContent" style="padding:9px 18px;"><em>Copyright &copy; 2026 Harbour News, all rights reserved.</em><br><br><strong>Our address is:</strong><br>1 Pier Road, Example<br><br>Want to change how you receive these emails?<br>You can <a href="https://news.example.com/p" style="color:#656565;">update your preferences</a> or <a href="https://news.example.com/u" style="color:#656565;">unsubscribe from this list</a>.</td></tr></table></td></tr>
</table><!--[if (gte mso 9)|(IE)]></td></tr></table><![endif]--></td></tr></table></center></body></html>"""

INVOICE = """<html><head><meta charset="utf-8"><style>body{font-family:Arial,Helvetica,sans-serif;font-size:14px;color:#333}.box{max-width:640px;margin:0 auto;border:1px solid #ddd;padding:30px;box-shadow:0 0 10px rgba(0,0,0,.15)}
table.items{width:100%;border-collapse:collapse;margin:20px 0}table.items th{background:#eee;border-bottom:1px solid #ddd;text-align:left;padding:8px}table.items td{padding:8px;border-bottom:1px solid #eee}table.items td.num,table.items th.num{text-align:right}tr.total td{border-top:2px solid #333;font-weight:bold}.small{font-size:12px;color:#777;line-height:18px}h2{margin:0 0 4px}</style></head>
<body><div class="box"><table width="100%"><tr><td><h2>Boats &amp; Wood</h2><div class="small">2 Yard Street<br>1234 Example<br>Registration no. 12345678</div></td><td align="right" valign="top"><b style="font-size:24px">INVOICE</b><br>No. 10421<br>Date: 28 December 2026<br>Due: 11 January 2027</td></tr></table>
<p><b>To:</b><br>Ida Berg<br>5 Hill Road<br>1234 Example</p>
<table class="items"><tr><th>Description</th><th class="num">Quantity</th><th class="num">Price</th><th class="num">Amount</th></tr>
<tr><td>Oak board, planed, 28 mm</td><td class="num">12</td><td class="num">245.00</td><td class="num">2,940.00</td></tr><tr><td>Brass screws, 50 pcs<br><span class="small">Goes with the boards above</span></td><td class="num">4</td><td class="num">89.50</td><td class="num">358.00</td></tr><tr><td>Delivery</td><td class="num">1</td><td class="num">150.00</td><td class="num">150.00</td></tr>
<tr><td colspan="3" class="num">Subtotal</td><td class="num">3,448.00</td></tr><tr><td colspan="3" class="num">VAT 25 %</td><td class="num">862.00</td></tr><tr class="total"><td colspan="3" class="num">Total</td><td class="num">4,310.00</td></tr></table>
<p style="background:#fff8e1;border-left:4px solid #ffb300;padding:10px 14px">Please write the number of the invoice when you pay: <code>10421</code></p><hr><p class="small">Questions? Write to <a href="mailto:pay@example.com">pay@example.com</a> or call 12 34 56 78.</p></div></body></html>"""

OUTLOOK = """<html xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns:m="http://schemas.microsoft.com/office/2004/12/omml" xmlns="http://www.w3.org/TR/REC-html40"><head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"><meta name="Generator" content="Microsoft Word 15 (filtered medium)"><!--[if !mso]><style>v\\:* {behavior:url(#default#VML);} o\\:* {behavior:url(#default#VML);}</style><![endif]--><style><!--
/* Font Definitions */ @font-face {font-family:"Cambria Math"; panose-1:2 4 5 3 5 4 6 3 2 4;} @font-face {font-family:Calibri; panose-1:2 15 5 2 2 2 4 3 2 4;} @font-face {font-family:Aptos;}
/* Style Definitions */ p.MsoNormal, li.MsoNormal, div.MsoNormal {margin:0cm; font-size:11.0pt; font-family:"Calibri",sans-serif; mso-ligatures:standardcontextual; mso-fareast-language:EN-US;} a:link, span.MsoHyperlink {mso-style-priority:99; color:#0563C1; text-decoration:underline;} p.MsoListParagraph, li.MsoListParagraph {mso-style-priority:34; margin-top:0cm; margin-right:0cm; margin-bottom:0cm; margin-left:36.0pt; font-size:11.0pt; font-family:"Calibri",sans-serif;}
span.EmailStyle20 {mso-style-type:personal-reply; font-family:"Calibri",sans-serif; color:windowtext;} .MsoChpDefault {mso-style-type:export-only; font-size:10.0pt;} @page WordSection1 {size:612.0pt 792.0pt; margin:3.0cm 2.0cm 3.0cm 2.0cm;} div.WordSection1 {page:WordSection1;} @list l0 {mso-list-id:123;} ol {margin-bottom:0cm;} ul {margin-bottom:0cm;}
--></style><!--[if gte mso 9]><xml><o:shapedefaults v:ext="edit" spidmax="1026" /></xml><![endif]--></head><body lang="DA" link="#0563C1" vlink="#954F72" style="word-wrap:break-word"><div class="WordSection1">
<p class="MsoNormal"><span lang="EN-US" style="mso-fareast-language:EN-US">Hi Ida,<o:p></o:p></span></p><p class="MsoNormal"><span lang="EN-US"><o:p>&nbsp;</o:p></span></p><p class="MsoNormal"><span lang="EN-US">Thank you for the drawings. I have looked at them, and I have three small things:<o:p></o:p></span></p>
<ul style="margin-top:0cm" type="disc"><li class="MsoListParagraph" style="margin-left:0cm;mso-list:l0 level1 lfo1"><span lang="EN-US">The keel should be 20 mm wider at the back<o:p></o:p></span></li><li class="MsoListParagraph" style="margin-left:0cm;mso-list:l0 level1 lfo1"><span lang="EN-US">Can we use <b>oak</b> in place of pine?<o:p></o:p></span></li><li class="MsoListParagraph" style="margin-left:0cm"><span lang="EN-US">The price is <span style="background:yellow;mso-highlight:yellow">missing</span> on page 2<o:p></o:p></span></li></ul>
<p class="MsoNormal"><o:p>&nbsp;</o:p></p><p class="MsoNormal">Best regards<o:p></o:p></p><p class="MsoNormal"><b><span style="font-size:12.0pt;color:#1F3864">Bo Lind</span></b><o:p></o:p></p><p class="MsoNormal"><span style="font-size:10.0pt;font-family:&quot;Arial&quot;,sans-serif;color:gray">Yard manager | Boats &amp; Wood<br>T: +00 12 34 56 78 | <a href="https://www.example.com/"><span style="color:#0563C1">www.example.com</span></a></span><o:p></o:p></p>
<p class="MsoNormal"><!--[if gte vml 1]><v:shape id="_x0000_i1025" type="#_x0000_t75" style='width:105pt;height:30pt'><v:imagedata src="cid:image001.png@01DB" o:title="logo"/></v:shape><![endif]--><![if !vml]><img width="140" height="40" style="width:1.4583in;height:.4166in" id="Picture_x0020_1" src="cid:image001.png@01DB" alt="logo"><![endif]><o:p></o:p></p><p class="MsoNormal"><o:p>&nbsp;</o:p></p>
<div><div style="border:none;border-top:solid #E1E1E1 1.0pt;padding:3.0pt 0cm 0cm 0cm"><p class="MsoNormal"><b><span lang="EN-US">From:</span></b><span lang="EN-US"> Ida Berg &lt;ida@example.com&gt; <br><b>Sent:</b> Monday, December 28, 2026 9:14 AM<br><b>To:</b> Bo Lind &lt;bo@example.org&gt;<br><b>Cc:</b> Clara Holm &lt;clara@example.org&gt;<br><b>Subject:</b> Drawings<o:p></o:p></span></p></div></div><p class="MsoNormal"><o:p>&nbsp;</o:p></p><p class="MsoNormal"><span lang="EN-US">Hi Bo,<o:p></o:p></span></p><p class="MsoNormal"><span lang="EN-US">Here are the drawings we talked about. The table has the sizes.<o:p></o:p></span></p>
<table class="MsoTableGrid" border="1" cellspacing="0" cellpadding="0" style="border-collapse:collapse;border:none"><tr><td width="201" valign="top" style="width:150.55pt;border:solid windowtext 1.0pt;padding:0cm 5.4pt 0cm 5.4pt"><p class="MsoNormal"><b>Part</b><o:p></o:p></p></td><td width="120" valign="top" style="width:90.0pt;border:solid windowtext 1.0pt;border-left:none;padding:0cm 5.4pt 0cm 5.4pt"><p class="MsoNormal"><b>Length</b><o:p></o:p></p></td></tr><tr><td width="201" valign="top" style="width:150.55pt;border:solid windowtext 1.0pt;border-top:none;padding:0cm 5.4pt 0cm 5.4pt"><p class="MsoNormal">Keel<o:p></o:p></p></td><td width="120" valign="top" style="width:90.0pt;border-top:none;border-left:none;border-bottom:solid windowtext 1.0pt;border-right:solid windowtext 1.0pt;padding:0cm 5.4pt 0cm 5.4pt"><p class="MsoNormal">4,200 mm<o:p></o:p></p></td></tr></table></div></body></html>"""

GMAIL = """<div dir="ltr"><div>Hi Bo,</div><div><br></div><div>Yes, Thursday is fine. I will bring the <b>samples</b> and we can look at the <a href="https://example.com/list">list</a> together.</div><div><br></div><ol><li>Oak</li><li>Ash<ul><li>only the light one</li></ul></li></ol><div><br clear="all"></div><div><div dir="ltr" class="gmail_signature" data-smartmail="gmail_signature"><div dir="ltr"><b>Ida Berg</b><div><font color="#666666" size="2">Example Boats</font></div></div></div></div></div><br><div class="gmail_quote gmail_quote_container"><div dir="ltr" class="gmail_attr">On Mon, 28 Dec 2026 at 14:02, Bo Lind &lt;<a href="mailto:bo@example.org">bo@example.org</a>&gt; wrote:<br></div><blockquote class="gmail_quote" style="margin:0px 0px 0px 0.8ex;border-left:1px solid rgb(204,204,204);padding-left:1ex"><div dir="ltr">Hello Ida,<div><br></div><div>Can we meet on Thursday at two? I would like to see the wood before we order.</div><div><br></div><div>Bo</div></div><br><div class="gmail_quote"><blockquote class="gmail_quote" style="margin:0px 0px 0px 0.8ex;border-left:1px solid rgb(204,204,204);padding-left:1ex"><div dir="ltr">When do you have time?</div></blockquote></div></blockquote></div>"""

DARK = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark"><style>:root{{color-scheme:light dark;supported-color-schemes:light dark}}body{{margin:0;padding:0;background:#f4f4f7;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif}}.wrap{{max-width:570px;margin:0 auto;padding:32px 16px}}.card{{background:#ffffff;border-radius:12px;padding:40px;border:1px solid #e6e6ef}}h1{{font-size:22px;line-height:28px;color:#1a1a2e;margin:0 0 16px;font-weight:600}}p{{font-size:15px;line-height:24px;color:#51545e;margin:0 0 20px}}.btn{{display:inline-block;background:#5b5bd6;color:#ffffff !important;text-decoration:none;font-weight:600;font-size:15px;padding:12px 28px;border-radius:8px}}.code{{font-family:SFMono-Regular,Consolas,monospace;font-size:28px;letter-spacing:6px;background:#f1f1f6;border-radius:8px;padding:16px;text-align:center;color:#1a1a2e;margin:0 0 20px}}.foot{{text-align:center;font-size:12px;color:#9a9aae;padding-top:24px}}
@media (prefers-color-scheme: dark){{body{{background:#111118 !important}}.card{{background:#1c1c28 !important;border-color:#2c2c3c !important}}h1{{color:#ffffff !important}}p{{color:#c8c8d8 !important}}.code{{background:#2a2a3a !important;color:#fff !important}}}}</style></head><body><div class="wrap"><div class="card"><img src="{PIXEL}/mark.png" width="40" height="40" alt="Dock" style="display:block;margin-bottom:24px"><h1>Confirm your email address</h1><p>Use this code to finish signing up for Dock. It works for 10 minutes.</p><div class="code">482 913</div><p><a class="btn" href="https://dock.example.com/c">Confirm my address</a></p><p style="margin:0">If you did not ask for this, you can ignore it.</p></div><div class="foot">Dock, 1 Pier Road, Example<br>You get this because somebody used this address.</div></div></body></html>"""

WIDE = "<html><body style=\"font-family:Verdana;font-size:11px\"><p>Weekly numbers for all yards:</p><table border=1 cellspacing=0 cellpadding=4 width=1100><tr bgcolor=#003366>" + "".join(f"<th><font color=white>{h}</font></th>" for h in ["Yard", "Week", "Orders", "Delivered", "Late", "Returned", "Oak m3", "Pine m3", "Ash m3", "Hours", "Turnover", "Note"]) + "</tr>" + "".join(f"<tr{' bgcolor=#eef3f8' if r % 2 else ''}><td nowrap>{y}</td>" + "".join(f"<td align=right>{(r * 37 + c * 53) % 900 + 12}</td>" for c in range(10)) + f"<td>{n}</td></tr>" for r, (y, n) in enumerate([("North yard", "Closed on Friday"), ("South yard", ""), ("Harbour", "New saw from week 2"), ("Island", "Waits for the ferry")])) + "</table><p>Regards<br>Clara</p></body></html>"

CID = "<html><body><p>Hello Ida,</p><p>Here is how it looks today:</p><p><img src=\"cid:photo1\" width=\"400\"></p><p>And with the logo beside text <img src=\"cid:logo1\" height=\"24\" style=\"vertical-align:middle\"> in the line.</p><div style=\"text-align:center\"><img src=\"cid:photo1\" style=\"width:100%;max-width:300px;border-radius:10px\"></div><p>Bo</p></body></html>"

OLD = "<HTML><BODY><FONT FACE=\"Times New Roman\" SIZE=3>K\xe6re Ida,<BR><BR>Bl\xe5b\xe6rgr\xf8d og k\xf8dboller \x96 det er \x93dagens ret\x94 \x85 Pris: \x80 12,50<BR><BR><UL><LI>R\xf8dgr\xf8d<LI>Fl\xf8de</UL><B>\xc5bent</B> hver dag fra 9\x9617.</FONT></BODY></HTML>"

SHOP = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><link href="https://fonts.example.com/css?family=Playfair" rel="stylesheet"><style>@import url('https://fonts.example.com/css2?family=Inter:wght@400;700');@font-face{{font-family:'Shop Sans';src:url(https://img.example.com/s.woff2)}}
*{{box-sizing:border-box}}body{{margin:0;background:#ffffff;font-family:'Shop Sans','Inter',Georgia,serif;color:#222}}.row{{width:100%;max-width:600px;margin:0 auto}}.title{{font-family:'Playfair Display',Georgia,'Times New Roman',serif;font-size:30px;line-height:1.2;font-weight:400;text-align:center;margin:24px 0 8px}}.sub{{text-align:center;color:#777;font-size:14px;letter-spacing:.05em;text-transform:uppercase}}.item td{{padding:16px 0;border-bottom:1px solid #eee;vertical-align:top}}.item img{{border-radius:8px;display:block}}.name{{font-weight:700;font-size:15px}}.meta{{color:#888;font-size:13px}}.sum td{{padding:4px 0;font-size:14px}}</style></head><body>
<table role="presentation" class="row" align="center" cellpadding="0" cellspacing="0" border="0"><tr><td style="padding:24px 20px"><div class="title">Thank you for your order</div><div class="sub">Order 7731 &middot; 28 December</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:24px 0"><tr><td width="33%" style="border-top:4px solid #2e7d32;padding-top:8px;font-size:12px">Ordered</td><td width="33%" style="border-top:4px solid #2e7d32;padding-top:8px;font-size:12px;text-align:center">Packed</td><td width="34%" style="border-top:4px solid #ddd;padding-top:8px;font-size:12px;text-align:right">On its way</td></tr></table>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr class="item"><td width="96"><img src="{PIXEL}/p1.jpg" width="80" height="80" alt="Lamp"></td><td><div class="name">Brass lamp for the deck</div><div class="meta">Colour: warm white<br>Quantity: 1</div></td><td align="right" style="white-space:nowrap">649 kr.</td></tr><tr class="item"><td width="96"><img src="{PIXEL}/p2.jpg" width="80" height="80" alt="Rope"></td><td><div class="name">Rope, 12 mm, by the metre</div><div class="meta">Quantity: 25</div></td><td align="right" style="white-space:nowrap">375 kr.</td></tr></table>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="sum" style="margin-top:12px"><tr><td>Subtotal</td><td align="right">1,024 kr.</td></tr><tr><td>Delivery</td><td align="right">Free</td></tr><tr><td><b>Total</b></td><td align="right"><b>1,024 kr.</b></td></tr></table>
<div style="text-align:center;margin:28px 0"><a href="https://shop.example.com/o/7731" style="background:#222;color:#fff;padding:14px 32px;border-radius:999px;text-decoration:none;font-size:15px;display:inline-block">Follow your parcel</a></div>
<table role="presentation" width="100%"><tr><td width="50%" valign="top" style="font-size:13px;line-height:1.6"><b>Delivery address</b><br>Ida Berg<br>5 Hill Road<br>1234 Example</td><td width="50%" valign="top" style="font-size:13px;line-height:1.6"><b>Paid with</b><br>Card ending in 1234</td></tr></table></td></tr></table></body></html>"""

PLAIN = """<p>Hi Ida,</p><p>Just a short note: the boat is ready, and you can get it <em>any day</em> this week. The key is under the mat, and the engine has been looked at too, so you should not have to do anything but fill it up and go.</p><h3>What we did</h3><ul><li>New rope</li><li>Clean sails</li></ul><blockquote>Remember the life jackets</blockquote><p>See you,<br>Bo</p>"""

FLEX = f"""<html><head><style>body{{font:14px/1.5 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#24292f;background:#f6f8fa;margin:0}}.box{{max-width:544px;margin:24px auto;background:#fff;border:1px solid #d0d7de;border-radius:6px}}.head{{display:flex;align-items:center;gap:12px;padding:16px;border-bottom:1px solid #d0d7de}}.pill{{display:inline-block;padding:2px 10px;font-size:12px;font-weight:500;line-height:18px;border:1px solid transparent;border-radius:2em;background:#1a7f37;color:#fff}}pre{{background:#f6f8fa;border-radius:6px;padding:16px;font:12px/1.45 ui-monospace,Menlo,Consolas,monospace;overflow:auto}}code{{background:rgba(175,184,193,.2);padding:.2em .4em;border-radius:6px;font-size:85%;font-family:ui-monospace,monospace}}</style></head><body><div class="box"><div class="head"><img src="{PIXEL}/u.png" width="32" height="32" style="border-radius:50%"><div><strong>clara</strong> commented on <a href="https://code.example.com/42" style="color:#0969da;text-decoration:none">Make the keel wider #42</a></div></div><div style="padding:16px"><span class="pill">Open</span><p>I think <code>keel_width</code> is wrong here:</p><pre>let keel_width = 180;
if boat.length &gt; 4000 {{
    keel_width += 20;
}}</pre><p>Can you have a look?</p><p style="font-size:12px;color:#57606a;margin:0">&mdash;<br>Reply to this email directly, or <a href="https://code.example.com/m" style="color:#0969da">mute the thread</a>.</p></div></div></body></html>"""

MAILS = [
    # name, subject, html, charset said, inline pictures
    ("01-newsletter", "Newsletter", NEWS, "utf-8", {}),
    ("02-invoice", "Invoice 10421", INVOICE, "utf-8", {}),
    ("03-outlook", "SV: Drawings", OUTLOOK, "utf-8", {"image001.png@01DB": LOGO}),
    ("04-gmail", "Re: Thursday", GMAIL, "utf-8", {}),
    ("05-dark-code", "Confirm your address", DARK, "utf-8", {}),
    ("06-wide-table", "Weekly numbers", WIDE, "utf-8", {}),
    ("07-pictures", "How it looks", CID, "utf-8", {"photo1": PHOTO, "logo1": LOGO}),
    ("08-old-letters", "Dagens ret", OLD, "", {}),
    ("09-receipt", "Your order 7731", SHOP, "utf-8", {}),
    ("10-plain", "The boat is ready", PLAIN, "utf-8", {}),
    ("11-comment", "Make the keel wider", FLEX, "utf-8", {}),
    ("12-hybrid", "Welcome back", harder.HYBRID, "utf-8", {"photo1": PHOTO, "logo1": LOGO}),
    ("13-old-tags", "Club night", harder.OLDTAGS, "utf-8", {"photo1": PHOTO, "logo1": LOGO}),
    ("14-forward", "Fwd: The offer", harder.FORWARD, "utf-8", {}),
    ("15-night", "Your week in numbers", harder.NIGHT, "utf-8", {"logo1": LOGO}),
    ("16-hero", "Summer sale", harder.HERO, "utf-8", {"photo1": PHOTO}),
]


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for n, (name, subject, html, charset, pictures) in enumerate(MAILS):
        raw = html.encode(charset) if charset else html.encode("latin-1")
        head = f"From: Bo Lind <bo@example.org>\r\nTo: Ida Berg <ida@example.com>\r\nSubject: {subject}\r\nDate: Mon, 28 Dec 2026 10:{59 - n}:00 +0000\r\nMessage-ID: <look-{n}@example.org>\r\nMIME-Version: 1.0\r\n"
        coded = base64.encodebytes(raw).replace(b"\n", b"\r\n")
        body = f"Content-Type: text/html{'; charset=' + charset if charset else ''}\r\nContent-Transfer-Encoding: base64\r\n\r\n".encode() + coded
        if pictures:
            body = b"Content-Type: multipart/related; boundary=xx\r\n\r\n--xx\r\n" + body
            for cid, b in pictures.items():
                body += f"\r\n--xx\r\nContent-Type: image/png\r\nContent-ID: <{cid}>\r\nContent-Disposition: inline; filename={cid.split('@')[0].split('.')[0]}.png\r\nContent-Transfer-Encoding: base64\r\n\r\n".encode() + base64.encodebytes(b)
                html = html.replace(f"cid:{cid}", "data:image/png;base64," + base64.b64encode(b).decode())
            body += b"\r\n--xx--\r\n"
        with open(f"{out}/{name}.eml", "wb") as f:
            f.write(head.encode() + body)
        with open(f"{out}/{name}.html", "wb") as f:
            # A page on the web that shows mail has this line, and then a table takes the size of the letters around it.
            first = b"" if html.lower().startswith("<!doctype") else b"<!DOCTYPE html>"
            f.write(first + (html.encode("utf-8") if charset else b"<meta charset=windows-1252>" + raw))


if __name__ == "__main__":
    main()

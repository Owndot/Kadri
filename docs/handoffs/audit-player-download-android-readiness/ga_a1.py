"""Gesamtaudit A1: eigene Varianten mit dem unveraenderten Ablauf aus test_app_html_ext (Bedienung, Zaehler, CDP-Intent)."""
import os, test_app_html_ext as T, common as C
H16=b'\xff\xfe'+'<html><title>Login</title>'.encode('utf-16le')
K={ # Ziel nach Umleitung, Status, Typ, Koerper (None=MP4), Erwartung Uebergabe
 'xhtml-schreibweise':('',200,'APPLICATION/xhtml+XML;Q=1',b'<x/>',False),'liste-html':('',206,'video/mp4, text/html',b'<!',False),
 'tab-parameter':('login?x=1',206,'text/html\t;charset="utf-8"',b'\x00\x00',False),'utf16-ohne-typ':('',200,'',H16,False),
 'kommentar-doctype':('',200,'text/plain',b'<!-- a --><!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01//EN">',False),'status-401':('',401,'text/html',b'<html>',False),
 'medium-ohne-endung':('strom',206,'',None,True),'medium-falscher-typ':('strom',206,'text/plain',None,True),
 'GRENZE-206-ohne-typ':('login',206,'',b'<!',True),'GRENZE-json':('',200,'application/json',b'{"error":"login"}',True),
 'GRENZE-anderes-element':('',200,'',b'<p>Bitte anmelden</p>',True),'GRENZE-html-spaet':('',200,'',b' '*1100+b'<html>',True)}
T.CASES={k:K[k] for k in os.environ['GA_ONLY'].split(',')}
T.main(); C.done(); raise SystemExit(C.exit_code())

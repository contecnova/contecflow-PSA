---
titulo: E-signature
resumen: Request a document's signature, follow who has signed and void what is no longer needed.
---
## Before you start

Requesting and voiding signatures is for management. Project managers can enter, but only see the requests that are theirs.

There are two ways to sign, depending on what your company has contracted:

| Way | How it works |
|---|---|
| With a signature service | The document is sent by email and each person signs online |
| {{pagina_esign.manual}} | It is signed elsewhere, for example on paper, and you record here who has signed |

At the top of the screen it says which services are connected. They are set up in Settings.

The document has to be in [Documents](app:/documents) first. If it is not, upload it: this is explained in [Documents, wiki and search](manual:documentos-y-wiki).

## Requesting a signature

The maintenance contract with Acme Industries has to be signed. Ana Torres signs first and then Acme's director.

1. Open [E-Signature](app:/esign) and press {{esign.nueva_solicitud}}.
2. In {{esign.document}}, choose the contract.
3. Enter the {{esign.subject}}: “Acme maintenance contract”.
4. Choose the {{esign.provider}}. If you have none connected, leave the manual option.
5. In {{esign.valid_days}}, enter how many days there are to sign, between 1 and 30.
6. Enter Ana's name and email, with order 1.
7. Press {{esign.add_signer}} and enter those of Acme's director, with order 2.
8. Press {{esign.request_signature}}.

The request appears first in the list, with how many people have signed and when it expires.

![Requesting a document's signature](captura:firma-electronica-nueva)

> [!importante] Check the emails before sending. If you get one wrong, the document reaches someone else.

## Knowing who still has to sign

1. Find the request in the list. The signers column says how many have signed.
2. Press the subject to see it person by person.

| Status | What it means |
|---|---|
| {{esign.status_draft}} | It has not been sent to anyone. This is normal with manual signing |
| {{esign.status_sent}} | The signers already have the email |
| {{esign.status_delivered}} | They have received it, but a signature is still missing |
| {{esign.status_completed}} | Everyone has signed |
| {{esign.status_declined}} | Someone did not want to sign |
| {{esign.status_voided}} | You voided it yourselves |

![The signature requests](captura:firma-electronica-lista)

Press one of the figures at the top to keep only the requests in that status, and {{esign.ver_todas}} to go back. From the request you can also open the document being signed.

## Recording a signature made on paper

**Manual signing only.**

1. Save the signed document in [Documents](app:/documents).
2. In [E-Signature](app:/esign), press the request's subject.
3. Find the person and press {{pagina_esign.marcar_firmado}}.
4. Repeat with each one when they sign.

With the last signature, the request changes to {{esign.status_completed}}.

> [!ojo] Mark a signature only if you have seen the signed document. A record is kept that you registered it, with the date and time.

## Voiding a request

Acme asks to change a clause, so that contract is no longer valid.

1. On the request's row, press {{pagina_esign.anular}} and confirm.
2. Upload the corrected version of the contract.
3. Create a new request with that document.

A voided request cannot be recovered and accepts no more signatures. Completed ones cannot be voided.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{esign.sin_proveedor_configurado}} | You can use manual signing, or connect a service in Settings |
| The button to request a signature does not appear | Only management has it. Pass them the document and the emails |
| The document is not in the list | Upload it to [Documents](app:/documents) first |
| It will not let you send the request | The document, the subject or a signer's email is missing |
| A signer receives nothing | With manual signing no emails are sent. If you use a service, ask them to check their spam folder |
| The date is highlighted | The deadline has passed. Void it and create another |

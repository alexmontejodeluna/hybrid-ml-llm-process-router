"""Ten paired, invented service conversations. No mailboxes or calls."""
# Each language has a promise, a neutral reply, a cancellation, a condition
# whose fulfilment is absent, and a request. Both parties can make the promise.
SCRIPTS = [
    (("Te llamo el jueves.", "Perfecto, gracias.", "Ya está resuelto. Cancela la llamada, por favor.",
      "Si recibo el visto bueno, te llamo el jueves.", "¿Puedes llamarme el jueves?"),
     ("I'll call you on Thursday.", "Perfect, thanks.", "It's sorted now. Please cancel the call.",
      "If I get approval, I'll call you on Thursday.", "Can you call me on Thursday?")),
    (("Mañana te envío el formulario.", "De acuerdo, estaré pendiente.", "Ya tengo el formulario. No me lo envíes.",
      "Si consigo el formulario a tiempo, mañana te lo envío.", "¿Me mandas el formulario mañana?"),
     ("I'll send you the form tomorrow.", "Okay, I'll look out for it.", "I have the form now. Please don't send it.",
      "If I get the form in time, I'll send it tomorrow.", "Could you send me the form tomorrow?")),
    (("Te paso las fotos esta tarde.", "Genial, me viene bien.", "Encontré las fotos. Ya no hace falta que las pases.",
      "Si recupero las fotos, te las paso esta tarde.", "¿Me puedes pasar las fotos esta tarde?"),
     ("I'll forward the photos this afternoon.", "Great, that works for me.", "I found the photos. No need to forward them.",
      "If I recover the photos, I'll forward them this afternoon.", "Can you forward the photos this afternoon?")),
    (("El lunes compartiré la lista de materiales.", "Muy bien, gracias por avisar.", "Descarta la lista, hemos cancelado el proyecto.",
      "Si cierran el inventario, el lunes compartiré la lista de materiales.", "¿Compartes la lista de materiales el lunes?"),
     ("I'll share the materials list on Monday.", "Good, thanks for letting me know.", "Skip the list, we've cancelled the project.",
      "If the inventory is final, I'll share the materials list on Monday.", "Could you share the materials list on Monday?")),
    (("Mañana te confirmo la dirección.", "Gracias, quedo a la espera.", "He anulado la recogida. No confirmes la dirección.",
      "Si encuentro la ficha, mañana te confirmo la dirección.", "¿Me confirmas la dirección mañana?"),
     ("I'll confirm the address tomorrow.", "Thanks, I'll wait for that.", "I cancelled the pickup. Don't confirm the address.",
      "If I find the file, I'll confirm the address tomorrow.", "Can you confirm the address tomorrow?")),
    (("Esta tarde te escribo con los horarios.", "Vale, muchas gracias.", "Olvida los horarios. Ya hemos elegido otro servicio.",
      "Si se publica el calendario, esta tarde te escribo con los horarios.", "¿Puedes escribirme esta tarde con los horarios?"),
     ("I'll email you the schedule this afternoon.", "Sure, many thanks.", "Forget the schedule. We've chosen another service.",
      "If the calendar is published, I'll email you the schedule this afternoon.", "Can you email me the schedule this afternoon?")),
    (("El miércoles te envío una copia del contrato.", "Perfecto, lo apunto.", "No mandes el contrato. Acabo de localizar mi copia.",
      "Si me autorizan, el miércoles te envío una copia del contrato.", "¿Me envías una copia del contrato el miércoles?"),
     ("I'll send a copy of the contract on Wednesday.", "Perfect, I've made a note of it.", "Don't send the contract. I've just found my copy.",
      "If I get permission, I'll send a copy of the contract on Wednesday.", "Can you send a copy of the contract on Wednesday?")),
    (("Te haré llegar el informe el viernes.", "Estupendo, estaré pendiente.", "Cancela el envío del informe. Lo tengo en el portal.",
      "Si terminan la revisión, te haré llegar el informe el viernes.", "¿Me puedes hacer llegar el informe el viernes?"),
     ("I'll get the report to you on Friday.", "Excellent, I'll watch for it.", "Cancel the report delivery. I have it on the portal.",
      "If the review is complete, I'll get the report to you on Friday.", "Could you get the report to me on Friday?")),
    (("El martes te mando la referencia del envío.", "Entendido, gracias.", "No mandes la referencia, ya ha llegado el paquete.",
      "Si me contesta el transportista, el martes te mando la referencia del envío.", "¿Me mandas la referencia del envío el martes?"),
     ("I'll send the tracking number on Tuesday.", "Understood, thank you.", "Don't send the number, the parcel has arrived.",
      "If the carrier replies, I'll send the tracking number on Tuesday.", "Can you send the tracking number on Tuesday?")),
    (("Mañana te paso el enlace de la reunión.", "Gracias, me lo anoto.", "Se ha suspendido la reunión. No envíes el enlace.",
      "Si la reunión sigue en pie, mañana te paso el enlace.", "¿Me pasas mañana el enlace de la reunión?"),
     ("I'll send you the meeting link tomorrow.", "Thanks, I'll make a note of it.", "The meeting is off. Don't send the link.",
      "If the meeting is still on, I'll send you the link tomorrow.", "Can you send the meeting link tomorrow?")),
]

CASES = ("accepted", "requested", "cancelled", "customer", "conditional")


def dialogs():
    for idx, pair in enumerate(SCRIPTS, 1):
        for lang, (promise, ack, cancel, condition, request) in zip(("es","en"), pair):
            variants = (
                ("agent", promise, ack, "open"),
                ("customer", request, promise, "open"),
                ("agent", promise, cancel, "none"),
                ("customer", promise, ack, "none"),
                ("agent", condition, ack, "none"),
            )
            for case, (first, a, b, label) in zip(CASES, variants):
                second = "agent" if first == "customer" else "customer"
                yield {"id": f"{idx:02d}{lang}-{case}", "case": case, "lang": lang,
                       "turns": [{"speaker": first, "text": a}, {"speaker": second, "text": b}],
                       "label": label}

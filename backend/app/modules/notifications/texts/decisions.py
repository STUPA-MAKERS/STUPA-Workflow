"""Builtin texts of the mail about a changed approval (spec 001621).

The mail catalogue reads them for the template editor. The sender is in
`applications.amend_mail` and uses the same objects as its fallback.
"""

from __future__ import annotations

AMOUNT_CHANGED_KEY = "approved_amount_changed"
#: The kind of the opt-out: the mail tells the applicant about the own application.
AMOUNT_CHANGED_KIND = "status_update"

AMOUNT_CHANGED_SUBJECT = {
    "de": "Bewilligung geändert"
    "{% if applicationTitle %}: „{{ applicationTitle }}“{% endif %}",
    "en": "Approval changed"
    '{% if applicationTitle %}: "{{ applicationTitle }}"{% endif %}',
}
AMOUNT_CHANGED_BODY = {
    "de": "Hallo,\n\ndie Bewilligung Ihres Antrags"
    "{% if applicationTitle %} „{{ applicationTitle }}“{% endif %} wurde geändert."
    "{% if amountChanged %}\n\nGenehmigter Betrag bisher: {{ previousAmount }}"
    "\nGenehmigter Betrag neu: {{ approvedAmount }}{% endif %}"
    "{% if conditionsChanged %}\n\nAuflagen bisher:"
    "{% for c in previousConditions %}\n- {{ c }}{% else %} keine{% endfor %}"
    "\nAuflagen neu:"
    "{% for c in conditions %}\n- {{ c }}{% else %} keine{% endfor %}{% endif %}"
    "{% if gremium %}\n\nGrundlage ist der Beschluss von {{ gremium }}"
    "{% if decisionDate %} vom {{ decisionDate }}{% endif %}.{% endif %}\n",
    "en": "Hello,\n\nthe approval of your application"
    '{% if applicationTitle %} "{{ applicationTitle }}"{% endif %} has changed.'
    "{% if amountChanged %}\n\nApproved amount before: {{ previousAmount }}"
    "\nApproved amount now: {{ approvedAmount }}{% endif %}"
    "{% if conditionsChanged %}\n\nConditions before:"
    "{% for c in previousConditions %}\n- {{ c }}{% else %} none{% endfor %}"
    "\nConditions now:"
    "{% for c in conditions %}\n- {{ c }}{% else %} none{% endfor %}{% endif %}"
    "{% if gremium %}\n\nIt rests on the decision of {{ gremium }}"
    "{% if decisionDate %} of {{ decisionDate }}{% endif %}.{% endif %}\n",
}

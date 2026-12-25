"""The City of Toronto's divisions and agencies, as lobbyists write them in the registry.

Whoever reports a contact types the office by hand, so one division has dozens of spellings and
several old names, and now and then the name of a member of its staff stands there instead. office()
gives the usual name of the ones listed here and None for all others; the raw table keeps what was typed.

The list is a module and not a file in seeds/, so that a change to it reloads the loader that uses it
(see code_files in ingest/__main__.py).
"""

import re

# (usual name, pattern of the text in small letters). The first that fits is taken, so an agency or a
# narrow name comes before a wide one. Old divisions are under the one that took over their work only
# where the City renamed them; "Planning, Urban Design" is City Planning.
OFFICES = tuple(
    (name, re.compile(pattern))
    for name, pattern in (
        # Agencies and boards with a name of their own.
        ("Toronto Transit Commission", r"\bttc\b|toronto transit com"),
        ("CreateTO", r"create ?to\b|build toronto|invest toronto|toronto port lands"),
        ("Toronto Parking Authority", r"parking auth|\btpa\b"),
        ("Toronto Zoo", r"\bzoo\b"),
        ("Exhibition Place", r"exhibition place"),
        ("Business improvement areas", r"\b\w*bia\b|business improvement"),
        ("The Atmospheric Fund", r"atmospheric|^taf\b"),
        ("Toronto Community Housing", r"community housing|\btchc?\b"),
        ("Toronto Police Service", r"\bpolice\b"),
        ("Toronto Public Library", r"public library"),
        ("TO Live", r"\bto ?live\b|sony centre|st\.? lawrence centre"),
        ("FIFA World Cup 2026 Secretariat", r"fifa|world cup"),
        ("Waterfront Secretariat", r"waterfront secr"),
        ("Major Capital Infrastructure Coordination", r"major capital infra"),
        ("Concept 2 Keys", r"concept ?(2|to) ?keys|\bc2k\b"),
        # The City's divisions.
        ("Development Review", r"development review"),
        ("Toronto Cyber Security", r"cyber|chief information security|\bciso\b"),
        (
            "Technology Services",
            r"technology ?serv|^technology|information (&|and) tech|information tech|^i ?(&|and)? ?t\b|\bi&t\b|^int enterprise|technology sector|"
            r"enterprise (application )?solution|technology infra",
        ),
        ("Toronto Paramedic Services", r"paramedic|\bems\b|emergency medical"),
        ("Fire Services", r"\bfire\b"),
        ("Toronto Emergency Management", r"emergency management"),
        ("Toronto Public Health", r"public health|board of health|medical officer"),
        (
            "Municipal Licensing & Standards",
            r"licen[cs]ing|licen[cs]e|\bml ?(&|and)? ?s\b|sign (by-?law|unit|variance)|sign unit",
        ),
        (
            "Transportation Services",
            r"transport(ation)? serv|^transportation$|traffic|transportation (infra|planning|dep|div)|automated vehicle|bridges|right[- ]of[- ]way",
        ),
        ("Transit Expansion", r"transit expansion|transit project"),
        ("Engineering & Construction Services", r"engineering|technical services"),
        ("Toronto Water", r"\bwater\b"),
        ("Solid Waste Management Services", r"solid waste|\bswms?\b"),
        ("Toronto Building", r"^(toronto )?buildings?( div.*| dep.*)?$|building div|building permit"),
        (
            "Economic Development & Culture",
            r"econo?mic ?dev|\bedc\b|cultural serv|film|entrepreneurship|business growth|^culture",
        ),
        ("Corporate Real Estate Management", r"real estate|facilities m|\bcrem\b|corporate security"),
        ("Purchasing & Materials Management", r"purchas|procurement|\bpmmd?\b"),
        ("Parks & Recreation", r"\bparks\b|\bpf ?(&|and)? ?r\b|recreation"),
        ("Environment, Climate & Forestry", r"environment|climate|forestry|energy|resilien"),
        ("Housing Secretariat", r"housing (secret|dev)|affordable housing"),
        ("Toronto Shelter & Support Services", r"shelter"),
        ("Seniors Services and Long-Term Care", r"long[- ]?term care|senior'?s? serv"),
        ("Children's Services", r"child"),
        ("Employment & Social Services", r"employment (&|and) social"),
        ("Social Development", r"social dev"),
        ("Customer Experience", r"customer exp|\b311\b"),
        ("Fleet Services", r"fleet"),
        ("Legal Services", r"legal|solicitor|litigation"),
        ("City Clerk's Office", r"\bclerk"),
        ("Court Services", r"court serv"),
        ("Indigenous Affairs Office", r"indigenous"),
        ("People & Equity", r"people (&|and)|people,|human res|equity"),
        ("Office of Partnerships", r"partnership"),
        (
            "Finance and treasury divisions",
            r"financ|treasur|teasur|\bcfo\b|revenue serv|accounting|controller|pension|internal audit",
        ),
        # Their offices go by the name of the group of divisions each one leads.
        (
            "Deputy city managers",
            r"deputy city man|\bdcm\b|deputy manager|development (&|and) growth|infrastructure (&|and) dev|^infrastructure serv|"
            r"corporate +serv|chief corporate|community (&|and) social serv|^cluster [abc]$|(citizen|internal) focused serv",
        ),
        (
            "City Manager's Office",
            r"city man|transformation office|recovery (&|and) rebuild|civic innovation|strategic (public|comm)",
        ),
        ("City Planning", r"planning|heritage pres"),
        (
            "Accountability officers",
            r"lobbyist reg|integrity com|ombud|auditor gen",
        ),
    )
)

# Offices of City Council, for the contacts with its members and their staff.
MAYOR, COUNCILLORS = "Mayor's Office", "Councillors' offices"


def office(text):
    """The usual name of a division or agency, or None for one that is not on the list."""
    text = " ".join((text or "").lower().replace("&amp;", "&").replace("’", "'").split())
    return next((name for name, pattern in OFFICES if pattern.search(text)), None)

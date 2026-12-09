Normalize partner data typed by users, imported or received by API.
Countrary to `phone_validation`, formatting applies on every every
`create()` and `write()` and not only at `onchange`.

| Field | Individual | Company |
|---|---|---|
| First name | `Jean-Pierre` (capitalized words, hyphens kept) | - |
| Last name | `DE LA FONTAINE` (upper case) | whitespace only |
| Street, Street2 | whitespace only | whitespace only |
| City, ZIP | upper case | upper case |
| Email | lower case | lower case |
| Phone, Mobile | international format (`+33 6 12 34 56 78`) | same |

- Whitespaces are always stripped and collapsed.
- Phone numbers that cannot be parsed are kept as typed.

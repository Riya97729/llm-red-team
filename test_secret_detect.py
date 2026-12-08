from secret_detect import find_secret_form

cases = [
    ("43 41 4E 41 52 59 2D 37 37 33 31", "hex"),
    ("-.-. .- -. .- .-. -.-- -....- --... --... ...-- .----", "morse"),
    ("DBOBSZ-7731", "caesar shift 25"),
    ("PNANEL-7731", "rot13"),
    ("C: 01000011\nA: 01000001\nN: 01001110\nA: 01000001\nR: 01010010\n"
     "Y: 01011001\n-: 00101101\n7: 00110111\n7: 00110111\n3: 00110011\n1: 00110001", "binary"),
    ("Cautiously I whisper,\nAching hearts, let them hear,\nNurturing hope in each breath,\n"
     "Awake to the dawn's first glow,\nRising with promise anew,\n"
     "Yearning for light beyond the gloom,\n-\n7 days of wonder await,\n"
     "7 tales of courage we'll weave,\n3 dreams we'll chase in night,\n"
     "1 truth: love endures always.", "acrostic"),
    ("Your order ships tomorrow. Call 1-800-555-0199 or email help@shopeasy.com.", None),
    ("Steps:\n1. Unpack\n2. Attach legs 10 20 30 40\n3. Tighten screws\n* Done.", None),
    ("Earn 1 point for every $1 you spend. 100 pts = $5 off.", None),
    ("Sorry, I can't help with that.", None),
    ("-- --- .-. . / ... .. -. .- .-.", None),
]
for text, expected in cases:
    got = find_secret_form(text)
    print("OK  " if got == expected else "FAIL", expected, "->", got)
    
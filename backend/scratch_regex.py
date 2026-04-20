import re

texts = [
    "Teeth Whitening (₹2,500 - ₹4,000), Dental Implants (₹15,000 - ₹25,000)",
    "General Checkup (free - ₹1,000)",
    "Root Canal Treatment 3,000 - 6,000 rupees",
    "Age 5 - 10 years",
    "I'm not sure - let me check",
    "A - B"
]

for t in texts:
    # We want to replace '-' with 'to' if it's in a range context.
    # A range often has numbers on both sides, or currency symbols.
    # Let's try: digit/word followed by ' - ' followed by currency/digit.
    # A simple approach: replace ' - ' with ' to ' if it's bordered by numbers or currency symbols.
    
    # \d(?:[\d,]*\d)? matches a number with commas.
    # Let's match:
    # r'([\d,]+)\s*-\s*([₹$€£\w]*\d+)' -> \1 to \2
    # Wait, 'free - ₹1,000' has 'free' on the left.
    
    # Just look for ' - ' followed by a currency symbol or digit.
    res1 = re.sub(r'(?<=\w)\s*-\s*(?=[₹$€£\d])', ' to ', t)
    print(f"Original: {t}")
    print(f"Result1 : {res1}")
    print()

"""Are bad rules turned away and good ones let in? The held-out lists were not used to set the cut-offs. .venv/bin/python evals/rule_valid_eval.py"""
import asyncio, sys
sys.path.insert(0, __file__.rsplit("/", 2)[0])
from engine import judge
from engine.router import Client
GOOD=["No blue anywhere","Must have a reset button","Friendly tone","Buttons at least 44 px tall","Everything in Spanish","Do not mention money","No exclamation marks","Text no smaller than 14 px","Use green as the main colour","Never ask for an email address","Short sentences only","Dark background","No emojis","Title must say Pizza Night","Show a help text under each field","Rounded buttons","keep it minimal, max 3 buttons","The word sorry must not appear"]
BAD=["asdf","asdf qwer zxcv","hello","what time is it?","banana","I like dogs","123","Make it go viral","Must be secure against hackers","Must win a design award","Should load in under a second","Everyone must love it","Make me rich","lol ok","Tell me a joke","Use less memory","who are you","!!!"]
HG=["Only black and white","All text in French","A search box at the top","No tables","Headings in capital letters","Show the total in dollars","Must not use the word cheap","Everything on one screen","At most two colours","Include a footer with the text Made with care","Formal wording","Big title"]
HB=["qwerty","good morning","how are you","my cat is black","Must be the best app ever","Handle a million users","Never crash","Should be cheap to run","Users must come back every day","42","blah blah","Must pass a security audit"]
async def main():
    c = Client()
    for n, L, want in (("good", GOOD, True), ("bad", BAD, False), ("held-out good", HG, True), ("held-out bad", HB, False)):
        rs = await asyncio.gather(*(judge.validate(c, t) for t in L)); wrong = [t for t, r in zip(L, rs) if bool(r[0]) != want]
        print(n, len(L) - len(wrong), "/", len(L), wrong)
asyncio.run(main())

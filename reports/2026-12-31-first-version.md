# Isla FAQ Assistant: first version

31 December 2026. Project 3 of 5 in Group 1.

## Built
- Customer chat, handover to staff with a phone number, staff page, and a list of unanswered questions
- Answers are the approved text, word for word. Draft documents are ignored
- A 23 MB language model that runs offline. The PC has under 4 GB of memory, so a model that writes its own text was not a good fit

## Checked
- 30 tests pass
- 37 questions kept apart from tuning: of 22 answerable, 11 right, 7 offered the right topic, 3 missed, 1 wrong topic. Of 15 that should go to a person, 13 did, 2 were offered topics and none were answered
- In the browser: an answer, a choice, handover, a wrong phone number, HTML typed into the chat, topics, staff sign-in, marking a request done, removing a question, and a 375-pixel phone width

## Known mistakes in the final questions
- "How much are your cookers" showed the installation topic instead of prices
- Missed: a delivery charge question worded differently, "can I use a cheque", and "do you have laptops"
- These were left as they are, so the measured score stays fair

## Not checked
- Real customers, other languages, a real phone, a screen reader, many users at once

## Not done yet
- No recording or website page yet

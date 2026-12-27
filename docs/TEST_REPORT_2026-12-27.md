# Website test report, 27 December 2026

The whole site was run on a test computer with the same web server as the live site. Every page was opened as a visitor, homeowner, architect, contractor and administrator, on a computer screen and on a phone screen, and every button in the page was pressed (except delete and sign out). Then one full story was played with four new accounts. AI models were switched off in this test, so replies written by the AI itself were not judged.

## Result

| What | Tested | Result |
|---|---|---|
| Public pages | 36 | all open, nothing cut off on a phone |
| Homeowner pages | 25 | all open |
| Architect pages | 26 | all open |
| Contractor pages | 27 | all open |
| Administrator pages | 22 | all open, one button was broken (fixed) |
| Full story with four new accounts | 24 steps | all pass |
| Designs from brief to finished house | 7 made in the browser | all finished, every requested item in the design |
| House sizes tried in the design engine | 45 (9 societies, 5 sizes) | 44 fit; 3 marla in DHA Multan does not, and the site says so |
| Rules search | 144 questions, 15 societies | 144 correct |
| Website tests | 149 | all pass |
| Server tests | 1,027 pass | no new failure; 20 old tests still fail (see below) |

The full story: sign up as homeowner, architect and contractor; send a licence; administrator approves; homeowner posts two jobs; both professionals bid; bids accepted; milestone added, submitted, approved and marked paid; site log; design made with the guided form; PDF, DXF and other files downloaded; design shared with the architect, who opens it; problem report reaches the administrator; notifications arrive.

## Faults found and fixed

| Fault | Who met it | Now |
|---|---|---|
| Several people downloading drawings together used 3.7 GB of memory and stopped the server; some PDFs came out broken | everyone | one download is made at a time, 0.8 GB at most in the same test, all files whole |
| A 10 marla house with drawing and dining room could not be designed for LDA, DHA Multan and others | homeowner | works |
| The search by meaning over the rules was not built, and the word search was from November and knew 6 societies | design planner | both are built with every update |
| Drawings carried the line "bylaws verified" and LDA or DHA clause numbers that did not belong to the plot's society, and a fixed old date | homeowner, architect | the sheet names the rules really used, says it is not an approval, and has the day's date |
| Licence upload offered JPG and PNG, but the server takes PDF only; PDFs saved from LibreOffice were refused | architect, contractor | the page says PDF, and those PDFs are accepted |
| A bid went out with a ready price (Rs 150,000 or Rs 4,500,000) and a sentence the person never wrote | architect, contractor | boxes start empty; price and days are needed |
| Architects saw building jobs and contractors saw drawing jobs | both | each sees their own kind |
| New jobs and milestones started with fixed dates in December 2026, a city and a budget | homeowner | empty, and past days cannot be picked |
| "Test connection" on the AI page crashed | administrator | works |
| The word GATE lay over DRIVEWAY on the plan | everyone | moved to the corner |

## Still open

- 20 old automatic tests fail. They failed before this work too. Most describe how the site worked earlier (for example 14 styles, now 20) and need rewriting, not the site.
- Real e-mail, Google sign-in and AI answers need the live server's keys, so they are not covered here.
- Rules read from the societies' websites should be confirmed with each office before building. FDA's file is marked draft.

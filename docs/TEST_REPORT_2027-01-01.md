# Test report, 1 January 2027

The finished site was tested from sign-up to a paid milestone with four new accounts (homeowner, architect, contractor,
administrator) in a real browser. The AI service was switched off. All 73 cases with their steps are in the project report, Section 4.8.

| Test run | Cases | Result |
|---|---|---|
| End-to-end test cases | 73 | 69 pass, 4 fail |
| Server tests (pytest, 129 files) | 1,061 run | all pass; 130 skipped (older AI path, or designs and keys of one computer) |
| Website tests (Vitest, 35 files) | 150 | all pass |
| Rules search | 144 questions, 15 societies | 144 correct |

## Open points

| What | Why | Next |
|---|---|---|
| Opening the builders' pages | the test computer has no access to outside sites | press Check now on the live server |
| 30 x 60 ft with 4 bedrooms and a drawing room in DHA Lahore, CDA, QDA, Karachi | does not fit; 3 bedrooms do, and the site says so | try one bedroom on the roof level |
| 3 marla in DHA Multan | bedrooms come out 9 ft wide, the rule asks for 10 ft | ask the society |
| Google sign-in on the live site | the keys are not set on the server | set them and test |

## Faults found today and repaired

- A price approved for Karachi was written over the Lahore price.
- "New variation" and "Share" could not be read in the light theme.
- The interview stored "Not sure, you decide" as a wish.
- The change window asked to choose an option and showed none.
- Architects saw "Shared by undefined", and no design on the Building Regulations page although one was shared with them.
- Builders' rates had no office address and were not checked again.

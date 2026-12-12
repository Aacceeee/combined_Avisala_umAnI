# umAnI Development Log

## Draft status


## M1 — Scenario, track, and access matrix

### Week 12 — Entry 1: Reviewing G1-G8

**Written by (review and sign): Mark Paul Calvelo**

1. **What did we build or decide?** We reviewed the G1-G8 security gates and
   compared them with the current project.
2. **What problem or error did we hit?** Several gates had not been implemented
   yet. No exact error message was recorded; the observed problem was missing
   controls.
3. **How did we find and fix it?** We checked the gate requirements against
   the project and identified the remaining gaps. This entry records discovery;
   the implementation is recorded in Entry 2.
4. **What was the security decision, and why?** We would not call a gate passed
   just because a screen existed; access controls needed to be enforced and
   evidenced.
5. **What did we learn, and what is next?** A checklist exposed gaps early.
   Next, implement the missing controls and check each one against evidence.

### Week 12 — Entry 2: Closing the identified access-control gaps

**Written by (review and sign): Mark Paul Calvelo**

1. **What did we build or decide?** We implemented the remaining gaps found
   during the G1-G8 review and updated the access-control work.
2. **What problem or error did we hit?** The incomplete gates meant the
   intended access restrictions were not all represented in the system.
3. **How did we find and fix it?** We used the gate review to identify the
   missing requirements and worked through the remaining implementation.
   Confirm the exact controls/files changed before signing this entry.
4. **What was the security decision, and why?** Keep authorization on the
   protected operation, not only in the user interface, so a client cannot
   grant itself permissions.
5. **What did we learn, and what is next?** Each requirement needs a test or
   other evidence. Next, complete the threat model and validate the role matrix.

## M2 — Threat model and Gate Check 1

### Week 14 — Entry 3: S1 identity lifecycle and administration

**Written by (review and sign): Marc Ace Evangelista**

1. **What did we build or decide?** We worked on S1 identity lifecycle and
   administrator account management.
2. **What problem or error did we hit?** An Admin could not assign a role to an
   account. No exact error text was captured.
3. **How did we find and fix it?** The role-assignment workflow exposed the
   missing capability. The team investigated it; the fix is described in
   Entry 4.
4. **What was the security decision, and why?** Role assignment must be
   restricted to an authorized Admin because changing a role changes access.
5. **What did we learn, and what is next?** Identity management includes
   authorization as well as account creation. Next, test allowed and denied
   role changes.

### Week 14 — Entry 4: Fixing Admin role assignment

**Written by (review and sign): Marc Ace Evangelista**

1. **What did we build or decide?** We implemented the missing Admin role
   assignment capability.
2. **What problem or error did we hit?** The Admin workflow did not let an
   authorized administrator assign a role.
3. **How did we find and fix it?** After reproducing the missing action, we
   implemented the role-assignment gap. Confirm the exact implementation and
   test evidence before signing.
4. **What was the security decision, and why?** Keep role changes permission
   checked on the server; a visible Admin button alone is not protection.
5. **What did we learn, and what is next?** Test both successful assignment
   and forbidden escalation. Next, verify self-escalation and last-Admin
   safeguards.

## M3 — Feature completion and Gate Check 2

### Week 16 — Entry 5: Finding the missing login lockout

**Written by (review and sign): Janline Lerio**

1. **What did we build or decide?** We reviewed the authentication behavior
   for repeated sign-in failures.
2. **What problem or error did we hit?** Repeated failed login attempts did
   not lock the account. No exact error message was recorded.
3. **How did we find and fix it?** Repeated attempts showed the missing
   behavior. We identified the need for a timed lockout; implementation is
   recorded in Entry 6.
4. **What was the security decision, and why?** Add a temporary lockout to
   reduce repeated password guessing while retaining a generic login response.
5. **What did we learn, and what is next?** Authentication controls need to be
   tested across repeated failures, not just a single bad password. Next,
   implement and test the timed lockout.

### Week 16 — Entry 6: Implementing the 15-minute lockout

**Written by (review and sign): Janline Lerio**

1. **What did we build or decide?** We implemented the account lockout for
   15 minutes after repeated failed sign-in attempts.
2. **What problem or error did we hit?** Before the change, repeated failures
   did not lock the account.
3. **How did we find and fix it?** The repeated-failure check exposed the gap;
   we added the timed lockout flow. The current code/tests use five failed
   attempts; confirm that threshold matches the team's implementation before
   signing.
4. **What was the security decision, and why?** Use a time-limited lockout
   rather than unlimited retries to slow guessing, and keep the failure
   message non-enumerating.
5. **What did we learn, and what is next?** A local test does not prove the
   hosted database lock is active. Next, verify deployment and check that
   direct Auth requests cannot bypass the intended protection.

## M4 — Peer testing, fixes, and submission

### Week 17 — Entry 7: Peer testing status

**Written by (review and sign): Mark Paul Calvelo**

1. **What did we build or decide?** We reviewed the M4 peer-testing
   requirement.
2. **What problem or error did we hit?** Peer testing has not been implemented
   or completed, so there are no peer findings or retest results to report.
3. **How did we find and fix it?** The milestone checklist showed the test
   evidence was absent. It is not fixed yet; schedule an authorized peer test
   and record the results.
4. **What was the security decision, and why?** Do not claim a clean
   penetration test or mark a test passed without evidence.
5. **What did we learn, and what is next?** Peer testing needs time for fixes
   and retests. Next, agree on scope, exchange tests with a peer, and track each
   finding through retest.

### Week 17 — Entry 8: Recording the remaining release blockers

**Written by (review and sign): Mark Paul Calvelo**

1. **What did we build or decide?** We recorded the current test and
   penetration-test status in
   [`test_and_pentest_report.md`](./test_and_pentest_report.md).
2. **What problem or error did we hit?** Peer testing is still not done. The
   latest local full-suite run also reported 39 failures, 1,125 passes, and
   3 skips; this is a blocker, not a passing result.
3. **How did we find and fix it?** We ran the local test suite and recorded
   the result. The failures and peer testing are not fixed/completed yet; do
   not claim otherwise.
4. **What was the security decision, and why?** Treat local automated tests,
   live production verification, and peer testing as different evidence.
5. **What did we learn, and what is next?** A report should expose unfinished
   work rather than hide it. Next, triage the failing tests, perform the peer
   test, apply fixes, and document retests.

## Source and confirmation notes

- The G1-G8, S1, role-assignment, and lockout narratives above are based on
  notes supplied by the team and should be checked by the named member.
- The current implementation documents a five-failure/15-minute lockout, but
  hosted lockout deployment is not confirmed.
- M4 peer testing remains not performed/evidenced. Entry 8 uses the latest
  local test result and is an AI-prepared draft for Mark to verify.
- “Avisala” is the team name, not an individual author signature.
- Replace these drafts with the members' own wording and sign-off; add exact
  calendar dates and any actual error text if the team has them.

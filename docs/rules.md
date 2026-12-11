# Scheduling rules

The core assigns people to music roles for one event. These seven rule families are implemented by eleven productions in [rules.json](../src/volunteer_scheduler/config/rules.json). The original Portuguese identifiers are preserved in the core.

## RC01

A person can only be assigned within their eligibility period, including both endpoints. The engine first derives ineligibility and then prohibits that person's assignments.

## RC02

A person with an active availability restriction cannot be assigned to the event. The engine first derives unavailability and then produces assignment prohibitions.

## RC03

An assignment requires a registered competence for that role that is valid on the event date. An expired or absent competence prohibits the assignment.

## RC04

Each person can play at most one instrument in the event.

## RC05

A person can combine an instrument with vocals only if the instrument role permits that combination. Percussion in the fictional test scenarios does not permit vocals.

## RC06

The number of assignments in each category must meet its minimum coverage. This is a lower bound. The model does not impose a category maximum or minimize the number of participants. An additional eligible vocalist can therefore be part of an optimal zero-cost schedule.

## RC07

An assignment costs zero when the person has no role preference or is assigned a preferred role. Assignment to another competent role costs one. The objective minimizes the sum of these costs. Rule firing priorities order inference; they do not introduce objective priority levels.

The independent verifier checks these requirements and recomputes the cost from the facts and assignments. It does not use the inferred conclusions or the CP-SAT model to decide whether a schedule is conformant.

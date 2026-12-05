# Cinema Ticket Booking System
## Database Requirements and Business Rules

### 1. Project Overview

The Cinema Ticket Booking System is a database application that allows customers to browse movies, view available screenings, select seats, and book cinema tickets.

The system uses temporary seat reservations to prevent multiple customers from booking the same seat simultaneously.

A customer has 10 minutes to confirm a temporary seat reservation. If the customer does not confirm within this period, the reserved seats become available again.

### 2. Main Objectives

- Store and manage customer information.
- Store movies and their details.
- Manage cinema halls and their seats.
- Schedule movie screenings.
- Allow customers to book seats for specific screenings.
- Prevent duplicate bookings of the same seat for the same screening.
- Support temporary seat reservations with a 10-minute expiration period.
- Maintain booking records and their statuses.

### 3. System Entities

The database will initially contain eight main entities:

| Entity | Description |
|---|---|
| Customers | Stores customer information. |
| Movies | Stores movie details. |
| Cinema Halls | Stores cinema hall information. |
| Seats | Stores the seats available in each hall. |
| Screenings | Stores movie schedules and screening details. |
| Bookings | Stores customer booking information. |
| Booking Tickets | Stores the individual tickets associated with each booking. |
| Seat Reservations | Manages temporary seat holds and confirmed seat allocations. |

### 4. Business Rules

#### Customers
1. Each customer has a unique customer ID.
2. A customer can make multiple bookings.
3. Each booking belongs to exactly one customer.
4. Each customer's email address must be unique.

#### Movies
1. Each movie has a unique movie ID.
2. A movie can have multiple screenings.
3. Each screening is associated with exactly one movie.

#### Cinema Halls and Seats
1. Each cinema hall has a unique hall ID.
2. A cinema hall contains multiple seats.
3. Each seat belongs to exactly one cinema hall.
4. A seat must have a unique position within its hall, identified by its row and seat number.

#### Screenings
1. Each screening has a unique screening ID.
2. Each screening is associated with one movie and one cinema hall.
3. A screening has a start time, end time, ticket price, and status.
4. A cinema hall can host multiple screenings at different times.
5. A screening's seats must belong to the hall assigned to that screening.

#### Bookings
1. Each booking has a unique booking ID.
2. Each booking belongs to one customer and one screening.
3. A booking can contain one or multiple tickets.
4. A booking has a status, booking date, and total amount.
5. Booking records should be retained even if a booking is cancelled or expires.

#### Booking Tickets
1. Each ticket belongs to exactly one booking.
2. Each ticket represents one seat for the booking's screening.
3. A booking cannot contain the same seat more than once.
4. Confirmed ticket records should be retained for booking history.

#### Seat Reservations
1. A seat can be reserved by only one customer at a time for a particular screening.
2. A temporary reservation is valid for 10 minutes.
3. A reservation must have an expiration timestamp.
4. If the customer confirms before expiration, the seat becomes booked.
5. If the reservation expires without confirmation, the seat becomes available again.
6. A seat already booked for a screening cannot be reserved by another customer.
7. A seat can be booked again for a different screening.

### 5. Booking Workflow

The booking process follows these steps:

1. The customer selects a movie screening.
2. The customer views the available seats.
3. The customer selects one or more seats.
4. The system checks whether the selected seats are available.
5. The system creates a pending booking and temporarily reserves the selected seats.
6. The reservation expires after 10 minutes.
7. If the customer confirms within 10 minutes, the booking becomes confirmed and the seats become booked.
8. If the customer does not confirm, the booking expires and the seats become available again.

### 6. Important Database Constraints

The database should enforce the following rules:

- Primary keys uniquely identify records.
- Foreign keys maintain relationships between tables.
- Unique constraints prevent duplicate customer emails.
- A seat position must be unique within its cinema hall.
- A seat must not be booked twice for the same screening.
- Ticket prices and booking amounts must not be negative.
- Movie duration must be greater than zero.
- A screening's end time must be later than its start time.
- Booking and reservation statuses must use valid values.

### 7. Transaction and Concurrency Requirements

The system must support concurrent booking attempts.

For example, if two customers try to reserve the same seat for the same screening at the same time:

- Only one reservation should succeed.
- The other customer should receive an unavailable-seat response.
- The database must not allow duplicate active reservations or confirmed tickets.
- Related booking and reservation changes should be handled atomically using database transactions.

The database design should also support safe transaction retries in CockroachDB when serialization conflicts occur.

### 8. Assumptions and Project Scope

- The project focuses on cinema ticket booking rather than general event booking.
- Each screening takes place in one cinema hall.
- A customer may book multiple seats in one booking.
- Temporary reservations last exactly 10 minutes.
- Expired reservations must be detected and released by the application or a transaction when necessary; expiration should not be assumed to happen automatically.
- Booking confirmation can be simulated for this project.
- Integration with real payment gateways is outside the initial database scope.
- The database will be implemented and tested using CockroachDB.

### 9. Expected Database Deliverables

The database implementation will include:

1. Entity Relationship Diagram (ERD).
2. SQL schema creation script.
3. SQL indexes script.
4. Sample data insertion script.
5. Database testing queries.
6. Database documentation.


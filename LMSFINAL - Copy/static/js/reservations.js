// Function to fetch and render reservations
async function fetchAndRenderReservations() {
  try {
    const response = await fetch("/api/staff/reservations");
    if (!response.ok) {
      throw new Error("Failed to fetch reservations");
    }
    const data = await response.json();
    
    // Update pending reservations table
    const pendingTable = document.querySelector("#pendingReservationsTable tbody");
    pendingTable.innerHTML = data.pending.map(res => `
      <tr>
        <td>
          <div class="d-flex align-items-center">
            <div>
              <div>${res.user_name}</div>
              <small class="text-muted">${res.user_email}</small>
            </div>
          </div>
        </td>
        <td>
          <div class="d-flex align-items-center">
            <img
              src="/static/${res.book_cover_image.replace('static/', '')}"
              alt="Book Cover"
              class="me-2"
              width="32"
            />
            <div>
              <div>${res.book_title}</div>
              <small class="text-muted">${res.book_author}</small>
            </div>
          </div>
        </td>
        <td>${res.reservation_date}</td>
        <td>
          <span class="badge bg-warning">Pending</span>
        </td>
        <td>
          <div class="btn-group">
            <button class="btn btn-sm btn-success" onclick="approveReservation(${res.reservation_id}, this)">
              <i class="fas fa-check"></i> Approve
            </button>
            <button class="btn btn-sm btn-danger" onclick="rejectReservation(${res.reservation_id}, this)">
              <i class="fas fa-times"></i> Deny
            </button>
          </div>
        </td>
      </tr>
    `).join('');

    // Update approved reservations table
    const approvedTable = document.querySelector("#approvedReservationsTable tbody");
    approvedTable.innerHTML = data.approved.map(res => `
      <tr class="reservation-row" data-status="${res.status}">
        <td>
          <div class="d-flex align-items-center">
            <div>
              <div>${res.user_name}</div>
              <small class="text-muted">${res.user_email}</small>
            </div>
          </div>
        </td>
        <td>
          <div class="d-flex align-items-center">
            <img
              src="/static/${res.book_cover_image.replace('static/', '')}"
              alt="Book Cover"
              class="me-2"
              width="32"
            />
            <div>
              <div>${res.book_title}</div>
              <small class="text-muted">${res.book_author}</small>
            </div>
          </div>
        </td>
        <td>${res.approval_date}</td>
        <td>${res.expiry_date}</td>
        <td>
          ${res.status === 'picked_up' 
            ? '<span class="badge bg-success">Picked Up</span>'
            : '<span class="badge bg-info">Ready for Pickup</span>'}
        </td>
        <td>
          <div class="btn-group">
            <button class="btn btn-sm btn-success" onclick="markAsPickedUp(${res.reservation_id}, this)" ${res.status === 'picked_up' ? 'disabled' : ''}>
              <i class="fas fa-check"></i> Mark Picked Up
            </button>
            <button class="btn btn-sm btn-danger" onclick="cancelReservation(${res.reservation_id}, this)" ${res.status === 'picked_up' ? 'disabled' : ''}>
              <i class="fas fa-times"></i> Cancel
            </button>
          </div>
        </td>
      </tr>
    `).join('');
  } catch (error) {
    console.error("Error:", error);
    alert("Failed to refresh reservations. Please try again.");
  }
}

// Function to approve a reservation
async function approveReservation(reservationId, button) {
  try {
    const response = await fetch(
      `/staff/reservation/${reservationId}/approve`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
      }
    );

    if (!response.ok) {
      throw new Error("Failed to approve reservation");
    }

    // Disable the buttons
    const btnGroup = button.closest(".btn-group");
    btnGroup.querySelectorAll("button").forEach((btn) => (btn.disabled = true));

    // Show success message
    alert("Reservation approved successfully");

    // Refresh the reservations data
    await fetchAndRenderReservations();
  } catch (error) {
    console.error("Error:", error);
    alert("Failed to approve reservation. Please try again.");
  }
}

// Function to reject a reservation
async function rejectReservation(reservationId, button) {
  // Show the reject modal
  const modal = new bootstrap.Modal(document.getElementById("rejectModal"));
  modal.show();

  // Store the reservation ID and button for later use
  window.currentRejectReservation = {
    id: reservationId,
    button: button,
  };
}

// Function to submit rejection
async function submitRejection() {
  const { id: reservationId, button } = window.currentRejectReservation;
  const reason = document.getElementById("rejectReason").value;
  const notes = document.getElementById("rejectNotes").value;

  if (!reason) {
    alert("Please select a reason for rejection");
    return;
  }

  try {
    const response = await fetch(`/staff/reservation/${reservationId}/deny`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        reason: reason,
        notes: notes,
      }),
    });

    if (!response.ok) {
      throw new Error("Failed to reject reservation");
    }

    // Disable the buttons
    const btnGroup = button.closest(".btn-group");
    btnGroup.querySelectorAll("button").forEach((btn) => (btn.disabled = true));

    // Hide the modal
    const modal = bootstrap.Modal.getInstance(
      document.getElementById("rejectModal")
    );
    modal.hide();

    // Show success message
    alert("Reservation rejected successfully");

    // Refresh the reservations data
    await fetchAndRenderReservations();
  } catch (error) {
    console.error("Error:", error);
    alert("Failed to reject reservation. Please try again.");
  }
}

// Function to mark reservation as picked up
async function markAsPickedUp(reservationId, button) {
  try {
    const response = await fetch(`/staff/reservation/${reservationId}/pickup`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
    });

    if (!response.ok) {
      throw new Error("Failed to mark reservation as picked up");
    }

    // Disable the buttons
    const btnGroup = button.closest(".btn-group");
    btnGroup.querySelectorAll("button").forEach((btn) => (btn.disabled = true));

    // Show success message
    alert("Reservation marked as picked up successfully");

    // Refresh the reservations data
    await fetchAndRenderReservations();
  } catch (error) {
    console.error("Error:", error);
    alert("Failed to mark reservation as picked up. Please try again.");
  }
}

// Function to cancel a reservation
async function cancelReservation(reservationId, button) {
  if (!confirm("Are you sure you want to cancel this reservation?")) {
    return;
  }

  try {
    const response = await fetch(`/staff/reservation/${reservationId}/cancel`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
    });

    if (!response.ok) {
      throw new Error("Failed to cancel reservation");
    }

    // Disable the buttons
    const btnGroup = button.closest(".btn-group");
    btnGroup.querySelectorAll("button").forEach((btn) => (btn.disabled = true));

    // Show success message
    alert("Reservation cancelled successfully");

    // Refresh the reservations data
    await fetchAndRenderReservations();
  } catch (error) {
    console.error("Error:", error);
    alert("Failed to cancel reservation. Please try again.");
  }
}

// Function to filter reservations
function filterReservations(filter) {
  const rows = document.querySelectorAll("#approvedReservationsTable tbody tr");
  const buttons = document.querySelectorAll(".btn-group .btn");

  // Update active button
  buttons.forEach((btn) => btn.classList.remove("active"));
  event.target.classList.add("active");

  rows.forEach((row) => {
    const status = row.dataset.status;
    switch (filter) {
      case "all":
        row.style.display = "";
        break;
      case "expiring":
        row.style.display = row.querySelector(".text-danger") ? "" : "none";
        break;
      case "picked":
        row.style.display = status === "picked_up" ? "" : "none";
        break;
    }
  });
}

// Initialize the page
document.addEventListener("DOMContentLoaded", function () {
  // Add event listener for reject form submission
  document
    .getElementById("rejectForm")
    .addEventListener("submit", function (e) {
      e.preventDefault();
      submitRejection();
    });
});

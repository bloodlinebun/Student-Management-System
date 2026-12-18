document.addEventListener("DOMContentLoaded", function () {

    const attendanceForm =
        document.getElementById("attendanceForm");

    if (!attendanceForm) {
        return;
    }

    const rows =
        document.querySelectorAll(".attendance-row");

    const presentCount =
        document.getElementById("presentCount");

    const absentCount =
        document.getElementById("absentCount");

    const pendingCount =
        document.getElementById("pendingCount");

    const markAllPresent =
        document.getElementById("markAllPresent");

    const markAllAbsent =
        document.getElementById("markAllAbsent");


    // UPDATE LIVE COUNTERS

    function updateCounters() {

        let present = 0;
        let absent = 0;
        let pending = 0;

        rows.forEach(function (row) {

            const selected = row.querySelector(
                'input[type="radio"]:checked'
            );

            if (!selected) {

                pending++;

            } else if (selected.value === "Present") {

                present++;

            } else if (selected.value === "Absent") {

                absent++;

            }

        });

        presentCount.textContent = present;
        absentCount.textContent = absent;
        pendingCount.textContent = pending;

    }


    // INDIVIDUAL ATTENDANCE

    attendanceForm.addEventListener("change", function () {

        updateCounters();

    });


    // MARK ALL PRESENT

    if (markAllPresent) {

        markAllPresent.addEventListener("click", function () {

            rows.forEach(function (row) {

                row.querySelector(
                    'input[value="Present"]'
                ).checked = true;

            });

            updateCounters();

        });

    }


    // MARK ALL ABSENT

    if (markAllAbsent) {

        markAllAbsent.addEventListener("click", function () {

            rows.forEach(function (row) {

                row.querySelector(
                    'input[value="Absent"]'
                ).checked = true;

            });

            updateCounters();

        });

    }


    // BEFORE SAVING ATTENDANCE

    attendanceForm.addEventListener("submit", function (event) {

        const pending = Number(pendingCount.textContent);

        if (pending > 0) {

            event.preventDefault();

            alert("Please mark attendance for every student.");

            return;

        }

        const confirmed = confirm(
            "Are you sure you want to save attendance?"
        );

        if (!confirmed) {

            event.preventDefault();

        }

    });


    // INITIAL COUNTERS

    updateCounters();

});
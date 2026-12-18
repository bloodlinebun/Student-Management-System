document.addEventListener("DOMContentLoaded", function () {

    const courseSelect = document.getElementById("course");
    const yearSelect = document.getElementById("year");

    if (!courseSelect || !yearSelect) {
        return;
    }

    const yearNames = [
        "First Year",
        "Second Year",
        "Third Year",
        "Fourth Year",
        "Fifth Year"
    ];

    function updateYears(selectedYear = "") {

        const selectedCourse =
            courseSelect.options[courseSelect.selectedIndex];

        const duration =
            Number(selectedCourse?.dataset.duration || 0);

        yearSelect.innerHTML = "";

        const defaultOption = document.createElement("option");

        defaultOption.value = "";

        defaultOption.textContent = duration
            ? "Select Year"
            : "Select Course First";

        yearSelect.appendChild(defaultOption);

        yearSelect.disabled = duration === 0;

        for (let i = 1; i <= duration; i++) {

            const option = document.createElement("option");

            option.value = i;

            option.textContent = yearNames[i - 1];

            if (String(i) === String(selectedYear)) {
                option.selected = true;
            }

            yearSelect.appendChild(option);
        }
    }

    courseSelect.addEventListener("change", function () {

        updateYears();

    });

    updateYears(yearSelect.dataset.selectedYear || "");

});
document.addEventListener("DOMContentLoaded", function () {

    const dataElement =
        document.getElementById("dashboardData");

    if (!dataElement) {
        return;
    }

    const data = JSON.parse(dataElement.textContent);


    // TODAY'S ATTENDANCE DONUT CHART

    const donut =
        document.getElementById("attendanceDonut");

    if (donut && data.totalStudents > 0) {

        const presentPercentage =
            data.present / data.totalStudents * 100;

        const absentPercentage =
            data.absent / data.totalStudents * 100;

        const absentEnd =
            presentPercentage + absentPercentage;

        donut.style.background = `
            conic-gradient(
                #16a34a 0% ${presentPercentage}%,
                #dc2626 ${presentPercentage}% ${absentEnd}%,
                #d97706 ${absentEnd}% 100%
            )
        `;

    }


    // LAST 7 DAYS ATTENDANCE CHART

    const trend =
        document.getElementById("attendanceTrend");

    if (!trend) {
        return;
    }

    data.labels.forEach(function (label, index) {

        const value = data.values[index];

        const column = document.createElement("div");

        column.className = "trend-column";


        // PERCENTAGE LABEL

        const percentage = document.createElement("div");

        percentage.className = "trend-value";

        percentage.textContent =
            value === null ? "N/A" : value + "%";


        // BAR TRACK

        const track = document.createElement("div");

        track.className = "trend-track";


        // BAR FILL

        const bar = document.createElement("div");

        bar.className = "trend-bar";

        if (value === null) {

            bar.style.height = "0%";

            track.classList.add("trend-no-data");

        } else {

            bar.style.height =
                Math.max(0, Math.min(100, value)) + "%";

            bar.style.background =
                value >= 75 ? "#16a34a" : "#dc2626";

        }


        // DATE LABEL

        const dateLabel = document.createElement("div");

        dateLabel.className = "trend-label";

        dateLabel.textContent = label;


        track.appendChild(bar);

        column.appendChild(percentage);

        column.appendChild(track);

        column.appendChild(dateLabel);

        trend.appendChild(column);

    });

});
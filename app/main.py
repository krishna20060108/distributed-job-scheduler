from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from app.database import get_connection
from app.routes.auth import router as auth_router
from app.routes.projects import router as projects_router
from app.routes.queues import router as queues_router
from datetime import datetime


# =========================================================
# APPLICATION
# =========================================================

app = FastAPI(
    title="Distributed Job Scheduler",
    description=(
        "Distributed Job Scheduler with Authentication, "
        "Projects, Queues, Jobs, Workers and Retry Support"
    ),
    version="1.0.0"
)


# =========================================================
# ROUTERS
# =========================================================

app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(queues_router)


# =========================================================
# HOME
# =========================================================

@app.get("/")
def home():
    return {
        "message": "Distributed Job Scheduler is running"
    }


# =========================================================
# DASHBOARD DATA
# =========================================================

@app.get("/dashboard/data")
def dashboard_data():

    conn = None
    cursor = None

    try:

        conn = get_connection()
        cursor = conn.cursor()

        # -------------------------------------------------
        # JOB COUNTS
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                COUNT(*),
                COUNT(*) FILTER (WHERE LOWER(status) = 'pending'),
                COUNT(*) FILTER (WHERE LOWER(status) = 'running'),
                COUNT(*) FILTER (
                    WHERE LOWER(status) IN
                    ('completed', 'success', 'successful')
                ),
                COUNT(*) FILTER (WHERE LOWER(status) = 'failed'),
                COUNT(*) FILTER (
                    WHERE retry_count IS NOT NULL
                    AND retry_count > 0
                )
            FROM jobs
            """
        )

        counts = cursor.fetchone()

        total_jobs = counts[0] or 0
        pending_jobs = counts[1] or 0
        running_jobs = counts[2] or 0
        completed_jobs = counts[3] or 0
        failed_jobs = counts[4] or 0
        retry_jobs = counts[5] or 0

        # -------------------------------------------------
        # ACTIVE WORKERS
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT COUNT(DISTINCT worker_id)
            FROM jobs
            WHERE worker_id IS NOT NULL
            """
        )

        worker_result = cursor.fetchone()
        active_workers = worker_result[0] or 0

        # -------------------------------------------------
        # RECENT JOBS
        # -------------------------------------------------

        cursor.execute(
            """
            SELECT
                id,
                job_name,
                queue_id,
                status,
                priority,
                run_at,
                retry_count,
                max_retries,
                created_at,
                worker_id
            FROM jobs
            ORDER BY id DESC
            LIMIT 20
            """
        )

        rows = cursor.fetchall()

        recent_jobs = []

        for job in rows:

            recent_jobs.append({
                "id": job[0],
                "job_name": job[1],
                "queue_id": job[2],
                "status": job[3],
                "priority": job[4],
                "run_at": job[5],
                "retry_count": job[6],
                "max_retries": job[7],
                "created_at": job[8],
                "worker_id": job[9]
            })

        # -------------------------------------------------
        # QUEUE INFORMATION
        # -------------------------------------------------

        queues = []

        try:

            cursor.execute(
                """
                SELECT
                    id,
                    name
                FROM queues
                ORDER BY id
                """
            )

            queue_rows = cursor.fetchall()

            for queue in queue_rows:

                queue_id = queue[0]
                queue_name = queue[1]

                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM jobs
                    WHERE queue_id = %s
                    """,
                    (queue_id,)
                )

                job_count = cursor.fetchone()[0] or 0

                queues.append({
                    "id": queue_id,
                    "name": queue_name,
                    "jobs": job_count
                })

        except Exception:

            queues = []

        # -------------------------------------------------
        # PROJECT INFORMATION
        # -------------------------------------------------

        projects = []

        try:

            cursor.execute(
                """
                SELECT *
                FROM projects
                ORDER BY id
                """
            )

            project_rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]

            for project in project_rows:

                project_data = {}

                for index, column in enumerate(columns):
                    project_data[column] = project[index]

                projects.append(project_data)

        except Exception:

            projects = []

        # -------------------------------------------------
        # WORKER INFORMATION
        #
        # Worker IDs are obtained from jobs because the
        # existing scheduler already stores worker_id there.
        # -------------------------------------------------

        workers = []

        try:

            cursor.execute(
                """
                SELECT
                    worker_id,
                    COUNT(*) AS processed_jobs,
                    COUNT(*) FILTER (
                        WHERE LOWER(status) = 'running'
                    ) AS running_jobs,
                    MAX(created_at) AS last_activity
                FROM jobs
                WHERE worker_id IS NOT NULL
                GROUP BY worker_id
                ORDER BY worker_id
                """
            )

            worker_rows = cursor.fetchall()

            for worker in worker_rows:

                workers.append({
                    "worker_id": worker[0],
                    "processed_jobs": worker[1],
                    "running_jobs": worker[2],
                    "last_activity": worker[3]
                })

        except Exception:

            workers = []

        return {
            "status": "online",
            "total_jobs": total_jobs,
            "pending_jobs": pending_jobs,
            "running_jobs": running_jobs,
            "completed_jobs": completed_jobs,
            "failed_jobs": failed_jobs,
            "retry_jobs": retry_jobs,
            "active_workers": active_workers,
            "recent_jobs": recent_jobs,
            "queues": queues,
            "projects": projects,
            "workers": workers
        }

    except Exception as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# PROFESSIONAL DASHBOARD
# =========================================================

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():

    return """
<!DOCTYPE html>

<html lang="en">

<head>

<meta charset="UTF-8">

<meta name="viewport"
      content="width=device-width, initial-scale=1.0">

<title>Distributed Job Scheduler</title>


<style>

/* =====================================================
   GLOBAL
   ===================================================== */

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {

    font-family:
        Inter,
        Arial,
        Helvetica,
        sans-serif;

    background: #f5f7fb;

    color: #1f2937;

}


/* =====================================================
   SIDEBAR
   ===================================================== */

.sidebar {

    position: fixed;

    left: 0;
    top: 0;

    width: 250px;

    height: 100vh;

    background:
        linear-gradient(
            180deg,
            #111827 0%,
            #172033 100%
        );

    color: white;

    padding: 24px 16px;

    z-index: 100;

}


.brand {

    display: flex;

    align-items: center;

    gap: 12px;

    padding: 8px 10px 28px;

    border-bottom:
        1px solid
        rgba(255,255,255,0.08);

}


.brand-icon {

    width: 42px;
    height: 42px;

    display: flex;

    align-items: center;
    justify-content: center;

    border-radius: 10px;

    background: #2563eb;

    font-size: 21px;

}


.brand-text {

    font-size: 17px;

    font-weight: 700;

    line-height: 1.3;

}


.brand-text span {

    color: #60a5fa;

}


.nav-title {

    color: #6b7280;

    font-size: 11px;

    font-weight: 700;

    text-transform: uppercase;

    letter-spacing: 1px;

    padding: 25px 12px 10px;

}


.nav {

    list-style: none;

}


.nav li {

    margin-bottom: 5px;

}


.nav button {

    width: 100%;

    border: none;

    background: transparent;

    color: #cbd5e1;

    padding: 12px 13px;

    border-radius: 8px;

    cursor: pointer;

    text-align: left;

    font-size: 14px;

    display: flex;

    align-items: center;

    gap: 12px;

    transition: 0.2s;

}


.nav button:hover {

    background: #1e293b;

    color: white;

}


.nav button.active {

    background: #2563eb;

    color: white;

    box-shadow:
        0 5px 15px
        rgba(37,99,235,0.25);

}


.nav-icon {

    width: 22px;

    text-align: center;

    font-size: 16px;

}


.sidebar-footer {

    position: absolute;

    bottom: 20px;

    left: 16px;

    right: 16px;

    background: #1e293b;

    padding: 13px;

    border-radius: 9px;

}


.server-status {

    display: flex;

    align-items: center;

    gap: 8px;

    font-size: 12px;

    color: #cbd5e1;

}


.online-dot {

    width: 8px;

    height: 8px;

    background: #22c55e;

    border-radius: 50%;

    box-shadow:
        0 0 8px
        rgba(34,197,94,0.7);

}


/* =====================================================
   MAIN
   ===================================================== */

.main {

    margin-left: 250px;

    min-height: 100vh;

}


/* =====================================================
   TOPBAR
   ===================================================== */

.topbar {

    height: 72px;

    background: white;

    border-bottom:
        1px solid #e5e7eb;

    display: flex;

    align-items: center;

    justify-content: space-between;

    padding: 0 30px;

    position: sticky;

    top: 0;

    z-index: 50;

}


.page-title h1 {

    font-size: 21px;

    font-weight: 700;

}


.page-title p {

    color: #6b7280;

    font-size: 12px;

    margin-top: 3px;

}


.top-actions {

    display: flex;

    align-items: center;

    gap: 14px;

}


.live {

    display: flex;

    align-items: center;

    gap: 7px;

    color: #15803d;

    background: #f0fdf4;

    padding: 7px 12px;

    border-radius: 20px;

    font-size: 12px;

    font-weight: 600;

}


.refresh {

    border: 1px solid #dbe1ea;

    background: white;

    padding: 9px 15px;

    border-radius: 7px;

    cursor: pointer;

    font-weight: 600;

    color: #374151;

}


.refresh:hover {

    background: #f8fafc;

}


.content {

    padding: 28px;

}


/* =====================================================
   PAGES
   ===================================================== */

.page {

    display: none;

}


.page.active {

    display: block;

}


/* =====================================================
   STAT CARDS
   ===================================================== */

.stats {

    display: grid;

    grid-template-columns:
        repeat(4, 1fr);

    gap: 18px;

    margin-bottom: 22px;

}


.stat-card {

    background: white;

    border: 1px solid #e7eaf0;

    border-radius: 12px;

    padding: 20px;

    box-shadow:
        0 2px 7px
        rgba(15,23,42,0.03);

}


.stat-top {

    display: flex;

    align-items: center;

    justify-content: space-between;

}


.stat-title {

    color: #6b7280;

    font-size: 13px;

    font-weight: 500;

}


.stat-icon {

    width: 38px;

    height: 38px;

    border-radius: 9px;

    display: flex;

    align-items: center;

    justify-content: center;

    font-size: 17px;

}


.blue {

    background: #eff6ff;

    color: #2563eb;

}


.orange {

    background: #fff7ed;

    color: #ea580c;

}


.green {

    background: #f0fdf4;

    color: #16a34a;

}


.red {

    background: #fef2f2;

    color: #dc2626;

}


.purple {

    background: #faf5ff;

    color: #9333ea;

}


.cyan {

    background: #ecfeff;

    color: #0891b2;

}


.stat-number {

    font-size: 28px;

    font-weight: 750;

    margin-top: 15px;

}


/* =====================================================
   GRID
   ===================================================== */

.grid-two {

    display: grid;

    grid-template-columns:
        1.5fr 1fr;

    gap: 20px;

    margin-bottom: 22px;

}


.panel {

    background: white;

    border: 1px solid #e7eaf0;

    border-radius: 12px;

    padding: 21px;

    box-shadow:
        0 2px 7px
        rgba(15,23,42,0.03);

}


.panel-header {

    display: flex;

    justify-content: space-between;

    align-items: center;

    margin-bottom: 20px;

}


.panel-header h2 {

    font-size: 16px;

}


.panel-header span {

    font-size: 11px;

    color: #6b7280;

}


/* =====================================================
   STATUS BARS
   ===================================================== */

.status-item {

    margin-bottom: 18px;

}


.status-header {

    display: flex;

    justify-content: space-between;

    font-size: 13px;

    margin-bottom: 7px;

}


.status-name {

    font-weight: 600;

}


.status-count {

    color: #6b7280;

}


.bar {

    width: 100%;

    height: 9px;

    background: #eef1f5;

    border-radius: 20px;

    overflow: hidden;

}


.bar-fill {

    height: 100%;

    width: 0%;

    border-radius: 20px;

    transition: width 0.5s;

}


.bar-pending {

    background: #f59e0b;

}


.bar-running {

    background: #3b82f6;

}


.bar-completed {

    background: #10b981;

}


.bar-failed {

    background: #ef4444;

}


/* =====================================================
   SYSTEM
   ===================================================== */

.system-grid {

    display: grid;

    grid-template-columns:
        repeat(2,1fr);

    gap: 12px;

}


.system-box {

    border: 1px solid #edf0f4;

    background: #f9fafb;

    padding: 15px;

    border-radius: 9px;

}


.system-box small {

    color: #6b7280;

    font-size: 11px;

}


.system-box strong {

    display: block;

    margin-top: 6px;

    font-size: 14px;

}


/* =====================================================
   TABLE
   ===================================================== */

.table-wrapper {

    overflow-x: auto;

}


table {

    width: 100%;

    border-collapse: collapse;

}


th {

    text-align: left;

    background: #f8fafc;

    color: #64748b;

    font-size: 11px;

    text-transform: uppercase;

    letter-spacing: .4px;

    padding: 13px;

    border-bottom:
        1px solid #e5e7eb;

}


td {

    padding: 14px 13px;

    font-size: 13px;

    border-bottom:
        1px solid #f0f2f5;

}


tr:hover td {

    background: #fafbfc;

}


/* =====================================================
   STATUS BADGES
   ===================================================== */

.badge {

    display: inline-flex;

    align-items: center;

    padding: 5px 9px;

    border-radius: 20px;

    font-size: 10px;

    font-weight: 700;

    text-transform: uppercase;

}


.badge-pending {

    background: #fef3c7;

    color: #92400e;

}


.badge-running {

    background: #dbeafe;

    color: #1d4ed8;

}


.badge-completed {

    background: #dcfce7;

    color: #166534;

}


.badge-failed {

    background: #fee2e2;

    color: #991b1b;

}


.badge-default {

    background: #e5e7eb;

    color: #374151;

}


/* =====================================================
   WORKER CARDS
   ===================================================== */

.worker-grid {

    display: grid;

    grid-template-columns:
        repeat(3, 1fr);

    gap: 16px;

}


.worker-card {

    border: 1px solid #e5e7eb;

    border-radius: 10px;

    padding: 18px;

}


.worker-header {

    display: flex;

    align-items: center;

    justify-content: space-between;

    margin-bottom: 15px;

}


.worker-name {

    font-weight: 700;

    font-size: 14px;

}


.worker-online {

    font-size: 10px;

    color: #16a34a;

    background: #f0fdf4;

    padding: 5px 8px;

    border-radius: 20px;

}


.worker-stats {

    display: grid;

    grid-template-columns:
        repeat(2,1fr);

    gap: 10px;

}


.worker-stat {

    background: #f8fafc;

    padding: 10px;

    border-radius: 7px;

}


.worker-stat small {

    color: #6b7280;

    display: block;

    font-size: 10px;

}


.worker-stat strong {

    display: block;

    margin-top: 4px;

}


/* =====================================================
   QUEUE CARDS
   ===================================================== */

.queue-grid {

    display: grid;

    grid-template-columns:
        repeat(3,1fr);

    gap: 16px;

}


.queue-card {

    border: 1px solid #e5e7eb;

    padding: 18px;

    border-radius: 10px;

}


.queue-name {

    font-size: 15px;

    font-weight: 700;

}


.queue-id {

    color: #94a3b8;

    font-size: 11px;

    margin-top: 3px;

}


.queue-jobs {

    font-size: 26px;

    font-weight: 700;

    margin-top: 18px;

}


.queue-label {

    color: #6b7280;

    font-size: 11px;

}


/* =====================================================
   EMPTY
   ===================================================== */

.empty {

    text-align: center;

    padding: 45px 20px;

    color: #94a3b8;

    font-size: 13px;

}


/* =====================================================
   FOOTER
   ===================================================== */

.footer {

    text-align: center;

    color: #94a3b8;

    font-size: 11px;

    padding: 25px;

}


/* =====================================================
   RESPONSIVE
   ===================================================== */

@media(max-width:1100px) {

    .stats {

        grid-template-columns:
            repeat(2,1fr);

    }

    .worker-grid,
    .queue-grid {

        grid-template-columns:
            repeat(2,1fr);

    }

    .grid-two {

        grid-template-columns:1fr;

    }

}


@media(max-width:750px) {

    .sidebar {

        width: 70px;

        padding: 15px 8px;

    }

    .brand-text,
    .nav-title,
    .nav button span,
    .sidebar-footer {

        display:none;

    }

    .brand {

        justify-content:center;

        padding: 8px 0 20px;

    }

    .nav button {

        justify-content:center;

    }

    .main {

        margin-left:70px;

    }

    .content {

        padding:18px;

    }

    .stats {

        grid-template-columns:1fr;

    }

    .worker-grid,
    .queue-grid {

        grid-template-columns:1fr;

    }

    .topbar {

        padding:0 15px;

    }

}

</style>

</head>


<body>


<!-- =====================================================
     SIDEBAR
     ===================================================== -->

<aside class="sidebar">

    <div class="brand">

        <div class="brand-icon">
            ⚡
        </div>

        <div class="brand-text">
            Distributed<br>
            <span>Scheduler</span>
        </div>

    </div>


    <div class="nav-title">
        Monitoring
    </div>


    <ul class="nav">

        <li>

            <button
                class="active"
                onclick="showPage('dashboard', this)">

                <span class="nav-icon">▦</span>

                <span>Dashboard</span>

            </button>

        </li>


        <li>

            <button
                onclick="showPage('jobs', this)">

                <span class="nav-icon">▤</span>

                <span>Jobs</span>

            </button>

        </li>


        <li>

            <button
                onclick="showPage('queues', this)">

                <span class="nav-icon">☷</span>

                <span>Queues</span>

            </button>

        </li>


        <li>

            <button
                onclick="showPage('projects', this)">

                <span class="nav-icon">▣</span>

                <span>Projects</span>

            </button>

        </li>


        <li>

            <button
                onclick="showPage('workers', this)">

                <span class="nav-icon">⚙</span>

                <span>Workers</span>

            </button>

        </li>


        <li>

            <button
                onclick="showPage('retries', this)">

                <span class="nav-icon">↻</span>

                <span>Retries & Failed</span>

            </button>

        </li>

    </ul>


    <div class="nav-title">
        Developer
    </div>


    <ul class="nav">

        <li>

            <button
                onclick="window.location.href='/docs'">

                <span class="nav-icon">◉</span>

                <span>API Documentation</span>

            </button>

        </li>


        <li>

            <button
                onclick="window.location.href='/redoc'">

                <span class="nav-icon">◈</span>

                <span>ReDoc</span>

            </button>

        </li>

    </ul>


    <div class="sidebar-footer">

        <div class="server-status">

            <span class="online-dot"></span>

            Scheduler Online

        </div>

    </div>

</aside>



<!-- =====================================================
     MAIN
     ===================================================== -->

<main class="main">


    <!-- =================================================
         TOPBAR
         ================================================= -->

    <header class="topbar">

        <div class="page-title">

            <h1 id="pageTitle">
                Dashboard
            </h1>

            <p id="pageSubtitle">
                Distributed Job Scheduler Monitoring
            </p>

        </div>


        <div class="top-actions">

            <div class="live">

                <span class="online-dot"></span>

                LIVE

            </div>


            <button
                class="refresh"
                onclick="loadDashboard()">

                ↻ Refresh

            </button>

        </div>

    </header>



    <div class="content">


        <!-- =================================================
             DASHBOARD PAGE
             ================================================= -->

        <section
            id="dashboard"
            class="page active">


            <!-- STATISTICS -->

            <div class="stats">


                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            Total Jobs
                        </span>

                        <div class="stat-icon blue">
                            ▤
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        id="totalJobs">

                        0

                    </div>

                </div>



                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            Pending Jobs
                        </span>

                        <div class="stat-icon orange">
                            ◷
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        id="pendingJobs">

                        0

                    </div>

                </div>



                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            Running Jobs
                        </span>

                        <div class="stat-icon blue">
                            ▶
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        id="runningJobs">

                        0

                    </div>

                </div>



                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            Completed Jobs
                        </span>

                        <div class="stat-icon green">
                            ✓
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        id="completedJobs">

                        0

                    </div>

                </div>


            </div>



            <div class="stats">


                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            Failed Jobs
                        </span>

                        <div class="stat-icon red">
                            !
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        id="failedJobs">

                        0

                    </div>

                </div>



                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            Jobs With Retries
                        </span>

                        <div class="stat-icon purple">
                            ↻
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        id="retryJobs">

                        0

                    </div>

                </div>



                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            Active Workers
                        </span>

                        <div class="stat-icon cyan">
                            ⚙
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        id="workerCount">

                        0

                    </div>

                </div>



                <div class="stat-card">

                    <div class="stat-top">

                        <span class="stat-title">
                            System Status
                        </span>

                        <div class="stat-icon green">
                            ●
                        </div>

                    </div>

                    <div
                        class="stat-number"
                        style="
                        font-size:18px;
                        color:#16a34a;
                        ">

                        ONLINE

                    </div>

                </div>


            </div>



            <!-- STATUS + SYSTEM -->

            <div class="grid-two">


                <div class="panel">

                    <div class="panel-header">

                        <h2>
                            Job Status Overview
                        </h2>

                        <span>
                            Live distribution
                        </span>

                    </div>


                    <div class="status-item">

                        <div class="status-header">

                            <span class="status-name">
                                Pending
                            </span>

                            <span
                                class="status-count"
                                id="pendingPercent">

                                0%

                            </span>

                        </div>

                        <div class="bar">

                            <div
                                id="pendingBar"
                                class="bar-fill bar-pending">

                            </div>

                        </div>

                    </div>



                    <div class="status-item">

                        <div class="status-header">

                            <span class="status-name">
                                Running
                            </span>

                            <span
                                class="status-count"
                                id="runningPercent">

                                0%

                            </span>

                        </div>

                        <div class="bar">

                            <div
                                id="runningBar"
                                class="bar-fill bar-running">

                            </div>

                        </div>

                    </div>



                    <div class="status-item">

                        <div class="status-header">

                            <span class="status-name">
                                Completed
                            </span>

                            <span
                                class="status-count"
                                id="completedPercent">

                                0%

                            </span>

                        </div>

                        <div class="bar">

                            <div
                                id="completedBar"
                                class="bar-fill bar-completed">

                            </div>

                        </div>

                    </div>



                    <div class="status-item">

                        <div class="status-header">

                            <span class="status-name">
                                Failed
                            </span>

                            <span
                                class="status-count"
                                id="failedPercent">

                                0%

                            </span>

                        </div>

                        <div class="bar">

                            <div
                                id="failedBar"
                                class="bar-fill bar-failed">

                            </div>

                        </div>

                    </div>


                </div>



                <div class="panel">

                    <div class="panel-header">

                        <h2>
                            System Information
                        </h2>

                    </div>


                    <div class="system-grid">


                        <div class="system-box">

                            <small>
                                Backend
                            </small>

                            <strong>
                                FastAPI
                            </strong>

                        </div>


                        <div class="system-box">

                            <small>
                                Database
                            </small>

                            <strong>
                                PostgreSQL
                            </strong>

                        </div>


                        <div class="system-box">

                            <small>
                                Architecture
                            </small>

                            <strong>
                                Distributed
                            </strong>

                        </div>


                        <div class="system-box">

                            <small>
                                Scheduler
                            </small>

                            <strong>
                                Multi Worker
                            </strong>

                        </div>


                        <div class="system-box">

                            <small>
                                Retry Support
                            </small>

                            <strong>
                                Enabled
                            </strong>

                        </div>


                        <div class="system-box">

                            <small>
                                Auto Refresh
                            </small>

                            <strong>
                                10 Seconds
                            </strong>

                        </div>


                    </div>

                </div>


            </div>



            <!-- RECENT JOBS -->

            <div class="panel">

                <div class="panel-header">

                    <h2>
                        Recent Jobs
                    </h2>

                    <span>
                        Latest 20 jobs
                    </span>

                </div>


                <div
                    id="recentJobs"
                    class="table-wrapper">

                    <div class="empty">
                        Loading jobs...
                    </div>

                </div>

            </div>


        </section>



        <!-- =================================================
             JOBS PAGE
             ================================================= -->

        <section
            id="jobs"
            class="page">

            <div class="panel">

                <div class="panel-header">

                    <h2>
                        Job Management
                    </h2>

                    <span>
                        All scheduler jobs
                    </span>

                </div>


                <div
                    id="allJobs"
                    class="table-wrapper">

                    <div class="empty">
                        Loading jobs...
                    </div>

                </div>

            </div>

        </section>



        <!-- =================================================
             QUEUES PAGE
             ================================================= -->

        <section
            id="queues"
            class="page">

            <div class="panel">

                <div class="panel-header">

                    <h2>
                        Queue Monitoring
                    </h2>

                    <span>
                        Scheduler queues
                    </span>

                </div>


                <div
                    id="queueList"
                    class="queue-grid">

                    <div class="empty">
                        Loading queues...
                    </div>

                </div>

            </div>

        </section>



        <!-- =================================================
             PROJECTS PAGE
             ================================================= -->

        <section
            id="projects"
            class="page">

            <div class="panel">

                <div class="panel-header">

                    <h2>
                        Projects
                    </h2>

                    <span>
                        Registered projects
                    </span>

                </div>


                <div
                    id="projectList"
                    class="table-wrapper">

                    <div class="empty">
                        Loading projects...
                    </div>

                </div>

            </div>

        </section>



        <!-- =================================================
             WORKERS PAGE
             ================================================= -->

        <section
            id="workers"
            class="page">

            <div class="panel">

                <div class="panel-header">

                    <h2>
                        Worker Monitoring
                    </h2>

                    <span>
                        Distributed workers
                    </span>

                </div>


                <div
                    id="workerList"
                    class="worker-grid">

                    <div class="empty">
                        Loading workers...
                    </div>

                </div>

            </div>

        </section>



        <!-- =================================================
             RETRIES PAGE
             ================================================= -->

        <section
            id="retries"
            class="page">

            <div class="panel">

                <div class="panel-header">

                    <h2>
                        Retries & Failed Jobs
                    </h2>

                    <span>
                        Reliability monitoring
                    </span>

                </div>


                <div
                    id="retryList"
                    class="table-wrapper">

                    <div class="empty">
                        Loading retry information...
                    </div>

                </div>

            </div>

        </section>


        <div class="footer">

            Distributed Job Scheduler
            &nbsp;•&nbsp;
            FastAPI + PostgreSQL
            &nbsp;•&nbsp;
            Live Monitoring Dashboard

        </div>


    </div>

</main>



<script>

/* =====================================================
   GLOBAL DATA
   ===================================================== */

let dashboardData = null;


/* =====================================================
   NAVIGATION
   ===================================================== */

function showPage(pageId, button) {

    document
        .querySelectorAll(".page")
        .forEach(page => {

            page.classList.remove("active");

        });


    document
        .getElementById(pageId)
        .classList.add("active");


    document
        .querySelectorAll(".nav button")
        .forEach(btn => {

            btn.classList.remove("active");

        });


    button.classList.add("active");


    const titles = {

        dashboard: [
            "Dashboard",
            "Distributed Job Scheduler Monitoring"
        ],

        jobs: [
            "Jobs",
            "Monitor and inspect scheduled jobs"
        ],

        queues: [
            "Queues",
            "Monitor scheduler queues"
        ],

        projects: [
            "Projects",
            "Registered scheduler projects"
        ],

        workers: [
            "Workers",
            "Distributed worker monitoring"
        ],

        retries: [
            "Retries & Failed Jobs",
            "Job retry and failure monitoring"
        ]

    };


    document.getElementById(
        "pageTitle"
    ).textContent = titles[pageId][0];


    document.getElementById(
        "pageSubtitle"
    ).textContent = titles[pageId][1];


    renderPage(pageId);

}


/* =====================================================
   STATUS CLASS
   ===================================================== */

function statusBadge(status) {

    if (!status) {

        return `
            <span class="badge badge-default">
                UNKNOWN
            </span>
        `;

    }


    const value =
        String(status).toLowerCase();


    let cls =
        "badge-default";


    if (value === "pending") {

        cls = "badge-pending";

    }

    else if (value === "running") {

        cls = "badge-running";

    }

    else if (
        value === "completed" ||
        value === "success" ||
        value === "successful"
    ) {

        cls = "badge-completed";

    }

    else if (value === "failed") {

        cls = "badge-failed";

    }


    return `
        <span class="badge ${cls}">
            ${escapeHtml(String(status))}
        </span>
    `;

}


/* =====================================================
   ESCAPE HTML
   ===================================================== */

function escapeHtml(value) {

    if (value === null ||
        value === undefined) {

        return "";

    }


    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");

}


/* =====================================================
   DATE
   ===================================================== */

function formatDate(value) {

    if (!value) {

        return "-";

    }


    try {

        return new Date(value)
            .toLocaleString();

    }

    catch {

        return value;

    }

}


/* =====================================================
   LOAD DASHBOARD
   ===================================================== */

async function loadDashboard() {

    try {

        const response =
            await fetch("/dashboard/data");


        if (!response.ok) {

            throw new Error(
                "Dashboard data unavailable"
            );

        }


        dashboardData =
            await response.json();


        updateDashboard();


    }

    catch(error) {

        console.error(error);

        document.getElementById(
            "recentJobs"
        ).innerHTML = `

            <div class="empty">

                Unable to connect to scheduler database.

                <br><br>

                Check FastAPI and PostgreSQL.

            </div>

        `;

    }

}


/* =====================================================
   UPDATE DASHBOARD
   ===================================================== */

function updateDashboard() {

    if (!dashboardData) {

        return;

    }


    const data =
        dashboardData;


    document.getElementById(
        "totalJobs"
    ).textContent =
        data.total_jobs;


    document.getElementById(
        "pendingJobs"
    ).textContent =
        data.pending_jobs;


    document.getElementById(
        "runningJobs"
    ).textContent =
        data.running_jobs;


    document.getElementById(
        "completedJobs"
    ).textContent =
        data.completed_jobs;


    document.getElementById(
        "failedJobs"
    ).textContent =
        data.failed_jobs;


    document.getElementById(
        "retryJobs"
    ).textContent =
        data.retry_jobs;


    document.getElementById(
        "workerCount"
    ).textContent =
        data.active_workers;


    updateBars(data);


    renderRecentJobs(data.recent_jobs);


    renderQueues(data.queues);


    renderProjects(data.projects);


    renderWorkers(data.workers);


    renderRetries(data.recent_jobs);


    renderAllJobs(data.recent_jobs);

}


/* =====================================================
   STATUS BARS
   ===================================================== */

function updateBars(data) {

    const total =
        Number(data.total_jobs) || 0;


    function percentage(value) {

        if (total === 0) {

            return 0;

        }

        return Math.round(
            (Number(value) / total) * 100
        );

    }


    const pending =
        percentage(data.pending_jobs);


    const running =
        percentage(data.running_jobs);


    const completed =
        percentage(data.completed_jobs);


    const failed =
        percentage(data.failed_jobs);


    document.getElementById(
        "pendingBar"
    ).style.width =
        pending + "%";


    document.getElementById(
        "runningBar"
    ).style.width =
        running + "%";


    document.getElementById(
        "completedBar"
    ).style.width =
        completed + "%";


    document.getElementById(
        "failedBar"
    ).style.width =
        failed + "%";


    document.getElementById(
        "pendingPercent"
    ).textContent =
        pending + "%";


    document.getElementById(
        "runningPercent"
    ).textContent =
        running + "%";


    document.getElementById(
        "completedPercent"
    ).textContent =
        completed + "%";


    document.getElementById(
        "failedPercent"
    ).textContent =
        failed + "%";

}


/* =====================================================
   JOB TABLE
   ===================================================== */

function buildJobTable(jobs) {

    if (!jobs ||
        jobs.length === 0) {

        return `
            <div class="empty">
                No jobs available.
            </div>
        `;

    }


    let html = `

        <table>

            <thead>

                <tr>

                    <th>ID</th>

                    <th>Job Name</th>

                    <th>Queue</th>

                    <th>Status</th>

                    <th>Priority</th>

                    <th>Retries</th>

                    <th>Worker</th>

                    <th>Created</th>

                </tr>

            </thead>

            <tbody>

    `;


    jobs.forEach(job => {

        html += `

            <tr>

                <td>
                    <strong>
                        #${escapeHtml(job.id)}
                    </strong>
                </td>

                <td>
                    ${escapeHtml(
                        job.job_name || "-"
                    )}
                </td>

                <td>
                    Queue ${escapeHtml(
                        job.queue_id ?? "-"
                    )}
                </td>

                <td>
                    ${statusBadge(job.status)}
                </td>

                <td>
                    ${escapeHtml(
                        job.priority ?? "-"
                    )}
                </td>

                <td>
                    ${escapeHtml(
                        job.retry_count ?? 0
                    )}
                    /
                    ${escapeHtml(
                        job.max_retries ?? 0
                    )}
                </td>

                <td>
                    ${escapeHtml(
                        job.worker_id ?? "-"
                    )}
                </td>

                <td>
                    ${formatDate(
                        job.created_at
                    )}
                </td>

            </tr>

        `;

    });


    html += `

            </tbody>

        </table>

    `;


    return html;

}


/* =====================================================
   RECENT JOBS
   ===================================================== */

function renderRecentJobs(jobs) {

    document.getElementById(
        "recentJobs"
    ).innerHTML =
        buildJobTable(
            (jobs || []).slice(0,10)
        );

}


/* =====================================================
   ALL JOBS
   ===================================================== */

function renderAllJobs(jobs) {

    const container =
        document.getElementById(
            "allJobs"
        );


    if (!container) {

        return;

    }


    container.innerHTML =
        buildJobTable(jobs);

}


/* =====================================================
   QUEUES
   ===================================================== */

function renderQueues(queues) {

    const container =
        document.getElementById(
            "queueList"
        );


    if (!queues ||
        queues.length === 0) {

        container.innerHTML = `

            <div class="empty">
                No queues found.
            </div>

        `;

        return;

    }


    let html = "";


    queues.forEach(queue => {

        html += `

            <div class="queue-card">

                <div class="queue-name">

                    ${escapeHtml(
                        queue.name || "Queue"
                    )}

                </div>

                <div class="queue-id">

                    Queue ID:
                    ${escapeHtml(queue.id)}

                </div>

                <div class="queue-jobs">

                    ${escapeHtml(queue.jobs)}

                </div>

                <div class="queue-label">

                    Jobs in queue

                </div>

            </div>

        `;

    });


    container.innerHTML = html;

}


/* =====================================================
   PROJECTS
   ===================================================== */

function renderProjects(projects) {

    const container =
        document.getElementById(
            "projectList"
        );


    if (!projects ||
        projects.length === 0) {

        container.innerHTML = `

            <div class="empty">

                No project information available.

            </div>

        `;

        return;

    }


    const columns =
        Object.keys(projects[0]);


    let html = `

        <table>

            <thead>

                <tr>

    `;


    columns.forEach(column => {

        html += `
            <th>
                ${escapeHtml(column)}
            </th>
        `;

    });


    html += `

                </tr>

            </thead>

            <tbody>

    `;


    projects.forEach(project => {

        html += `<tr>`;


        columns.forEach(column => {

            let value =
                project[column];


            if (value === null ||
                value === undefined) {

                value = "-";

            }


            html += `

                <td>
                    ${escapeHtml(value)}
                </td>

            `;

        });


        html += `</tr>`;

    });


    html += `

            </tbody>

        </table>

    `;


    container.innerHTML = html;

}


/* =====================================================
   WORKERS
   ===================================================== */

function renderWorkers(workers) {

    const container =
        document.getElementById(
            "workerList"
        );


    if (!workers ||
        workers.length === 0) {

        container.innerHTML = `

            <div class="empty">

                No worker activity recorded yet.

                <br><br>

                Start your worker process to see
                worker activity here.

            </div>

        `;

        return;

    }


    let html = "";


    workers.forEach(worker => {

        html += `

            <div class="worker-card">

                <div class="worker-header">

                    <div class="worker-name">

                        Worker
                        ${escapeHtml(
                            worker.worker_id
                        )}

                    </div>

                    <div class="worker-online">

                        ● ACTIVE

                    </div>

                </div>


                <div class="worker-stats">

                    <div class="worker-stat">

                        <small>
                            Jobs Processed
                        </small>

                        <strong>
                            ${escapeHtml(
                                worker.processed_jobs
                            )}
                        </strong>

                    </div>


                    <div class="worker-stat">

                        <small>
                            Running Jobs
                        </small>

                        <strong>
                            ${escapeHtml(
                                worker.running_jobs
                            )}
                        </strong>

                    </div>


                    <div class="worker-stat">

                        <small>
                            Last Activity
                        </small>

                        <strong>
                            ${formatDate(
                                worker.last_activity
                            )}
                        </strong>

                    </div>


                    <div class="worker-stat">

                        <small>
                            Status
                        </small>

                        <strong
                            style="color:#16a34a">

                            Online

                        </strong>

                    </div>

                </div>

            </div>

        `;

    });


    container.innerHTML = html;

}


/* =====================================================
   RETRIES
   ===================================================== */

function renderRetries(jobs) {

    const container =
        document.getElementById(
            "retryList"
        );


    const retryJobs =
        (jobs || []).filter(job => {

            return (
                Number(job.retry_count || 0) > 0 ||
                String(job.status || "")
                    .toLowerCase() === "failed"
            );

        });


    if (retryJobs.length === 0) {

        container.innerHTML = `

            <div class="empty">

                No failed or retried jobs.

            </div>

        `;

        return;

    }


    container.innerHTML =
        buildJobTable(retryJobs);

}


/* =====================================================
   RENDER CURRENT PAGE
   ===================================================== */

function renderPage(pageId) {

    if (!dashboardData) {

        return;

    }


    if (pageId === "dashboard") {

        renderRecentJobs(
            dashboardData.recent_jobs
        );

    }


    if (pageId === "jobs") {

        renderAllJobs(
            dashboardData.recent_jobs
        );

    }


    if (pageId === "queues") {

        renderQueues(
            dashboardData.queues
        );

    }


    if (pageId === "projects") {

        renderProjects(
            dashboardData.projects
        );

    }


    if (pageId === "workers") {

        renderWorkers(
            dashboardData.workers
        );

    }


    if (pageId === "retries") {

        renderRetries(
            dashboardData.recent_jobs
        );

    }

}


/* =====================================================
   INITIAL LOAD
   ===================================================== */

loadDashboard();


/* =====================================================
   AUTO REFRESH
   ===================================================== */

setInterval(
    loadDashboard,
    10000
);

</script>


</body>

</html>
"""


# =========================================================
# CREATE A NEW JOB
# =========================================================

@app.post("/jobs")
def create_job(
    job_name: str,
    queue_id: int = 1,
    priority: int = 1,
    run_at: datetime = None,
    max_retries: int = 3
):

    conn = None
    cursor = None

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id
            FROM queues
            WHERE id = %s
            """,
            (queue_id,)
        )

        queue = cursor.fetchone()

        if queue is None:

            raise HTTPException(
                status_code=404,
                detail="Queue not found"
            )


        if run_at is None:

            cursor.execute(
                """
                INSERT INTO jobs
                (
                    job_name,
                    queue_id,
                    priority,
                    max_retries
                )
                VALUES (%s, %s, %s, %s)
                RETURNING
                    id,
                    job_name,
                    queue_id,
                    status,
                    priority,
                    run_at,
                    retry_count,
                    max_retries,
                    worker_id
                """,
                (
                    job_name,
                    queue_id,
                    priority,
                    max_retries
                )
            )


        else:

            cursor.execute(
                """
                INSERT INTO jobs
                (
                    job_name,
                    queue_id,
                    priority,
                    run_at,
                    max_retries
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING
                    id,
                    job_name,
                    queue_id,
                    status,
                    priority,
                    run_at,
                    retry_count,
                    max_retries,
                    worker_id
                """,
                (
                    job_name,
                    queue_id,
                    priority,
                    run_at,
                    max_retries
                )
            )


        job = cursor.fetchone()

        conn.commit()


        return {

            "id": job[0],
            "job_name": job[1],
            "queue_id": job[2],
            "status": job[3],
            "priority": job[4],
            "run_at": job[5],
            "retry_count": job[6],
            "max_retries": job[7],
            "worker_id": job[8]

        }


    except HTTPException:

        raise


    except Exception as e:

        if conn:
            conn.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# GET ALL JOBS
# =========================================================

@app.get("/jobs")
def get_jobs():

    conn = None
    cursor = None

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                id,
                job_name,
                queue_id,
                status,
                priority,
                run_at,
                retry_count,
                max_retries,
                created_at,
                worker_id
            FROM jobs
            ORDER BY priority DESC, id
            """
        )

        jobs = cursor.fetchall()


        return [

            {
                "id": job[0],
                "job_name": job[1],
                "queue_id": job[2],
                "status": job[3],
                "priority": job[4],
                "run_at": job[5],
                "retry_count": job[6],
                "max_retries": job[7],
                "created_at": job[8],
                "worker_id": job[9]
            }

            for job in jobs

        ]


    except Exception as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# GET ONE JOB
# =========================================================

@app.get("/jobs/{job_id}")
def get_job(job_id: int):

    conn = None
    cursor = None

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                id,
                job_name,
                queue_id,
                status,
                priority,
                run_at,
                retry_count,
                max_retries,
                created_at,
                worker_id
            FROM jobs
            WHERE id = %s
            """,
            (job_id,)
        )

        job = cursor.fetchone()


        if job is None:

            raise HTTPException(
                status_code=404,
                detail="Job not found"
            )


        return {

            "id": job[0],
            "job_name": job[1],
            "queue_id": job[2],
            "status": job[3],
            "priority": job[4],
            "run_at": job[5],
            "retry_count": job[6],
            "max_retries": job[7],
            "created_at": job[8],
            "worker_id": job[9]

        }


    except HTTPException:

        raise


    except Exception as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# UPDATE JOB STATUS
# =========================================================

@app.put("/jobs/{job_id}")
def update_job_status(
    job_id: int,
    status: str
):

    conn = None
    cursor = None

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE jobs
            SET status = %s
            WHERE id = %s
            RETURNING
                id,
                job_name,
                queue_id,
                status,
                priority,
                run_at,
                retry_count,
                max_retries,
                worker_id
            """,
            (
                status,
                job_id
            )
        )

        job = cursor.fetchone()


        if job is None:

            raise HTTPException(
                status_code=404,
                detail="Job not found"
            )


        conn.commit()


        return {

            "id": job[0],
            "job_name": job[1],
            "queue_id": job[2],
            "status": job[3],
            "priority": job[4],
            "run_at": job[5],
            "retry_count": job[6],
            "max_retries": job[7],
            "worker_id": job[8]

        }


    except HTTPException:

        raise


    except Exception as e:

        if conn:
            conn.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# DELETE JOB
# =========================================================

@app.delete("/jobs/{job_id}")
def delete_job(job_id: int):

    conn = None
    cursor = None

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            DELETE FROM jobs
            WHERE id = %s
            RETURNING
                id,
                job_name,
                queue_id
            """,
            (job_id,)
        )

        job = cursor.fetchone()


        if job is None:

            raise HTTPException(
                status_code=404,
                detail="Job not found"
            )


        conn.commit()


        return {

            "message":
                "Job deleted successfully",

            "id": job[0],

            "job_name": job[1],

            "queue_id": job[2]

        }


    except HTTPException:

        raise


    except Exception as e:

        if conn:
            conn.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()
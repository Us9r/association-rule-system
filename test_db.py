from app import app, db, fp_growth_tasks, fp_growth_worker
import time

with app.app_context():
    task_id = 'test1'
    fp_growth_tasks[task_id] = {'status': 'running', 'progress': 0, 'step': 0, 'message': ''}
    
    fp_growth_worker(task_id, 0.10, 0.60, app.app_context())
    
    print(fp_growth_tasks[task_id])

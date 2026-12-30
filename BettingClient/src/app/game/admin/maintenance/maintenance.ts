import { Component, ChangeDetectionStrategy } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { NgbAlertModule } from '@ng-bootstrap/ng-bootstrap';
import { ClientConfigService } from '../../../service/client-config-service';
import { paths } from '../../../paths';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-maintenance',
  imports: [NgbAlertModule],
  changeDetection: ChangeDetectionStrategy.Eager,
  templateUrl: './maintenance.html'
})
export class Maintenance {
  // file uploads and downloads are not available in the static demo
  readonly demo = environment.demo;

  scheduledTasks: string[] = []
  serverAddress: string;
  alerts: Alert[] = []

  selectedFile: File | null = null;
  
  constructor(private http: HttpClient, private clientConfigService: ClientConfigService) {
    this.serverAddress = this.clientConfigService.clientConfig.endpoint.replace(/\/+$/, '');
    this.fetchScheduledTasks();
  }

  fetchScheduledTasks() {
    this.http.get<{scheduledTasks: string[]}>(paths.admin.maintenance.get)
      .subscribe({
        next: (maintenance: {scheduledTasks: string[]}) => {
          this.scheduledTasks = maintenance.scheduledTasks;
        },
        error: (err: HttpErrorResponse) => {
          console.error('Error fetching scheduled tasks:', err);
        }
      });
  }

  onFileSelected(event: any) {
    this.selectedFile = event.target.files[0];
  }

  uploadDB() {
    if (!this.selectedFile) {
      this.alerts.push({message: $localize`:@@noFile:No file selected!`, type: 'danger'} as Alert); 
      return;
    } 

    if (!confirm($localize`:@@confirmDbUpload:This will replace the live database, and all current data will be lost! Are you sure you want to continue?`)) {
      return;
    }

    const formData = new FormData();
    formData.append('database', this.selectedFile);

    let path = paths.admin.maintenance.dbUpload;

    this.http.post(path, formData, {responseType: 'text'})
      .subscribe({
        next: (message: string)=> {
          this.alerts.push({type: 'success', message: message});      
        },
        error: (err: HttpErrorResponse) => {
          this.alerts.push({type: 'danger', message: err.error});
        }      
      });
  }

  launchRequest(path: string) {
    this.http.get(path, {responseType: 'text'})
      .subscribe({
        next: (message: string)=> {
          this.alerts.push({type: 'success', message: message});
        },
        error: (err: HttpErrorResponse) => {
          //console.error('Error maintenance request:', err);
          this.alerts.push({type: 'danger', message: err.error});
        }
      });
  }

  close(alert: Alert) {
    this.alerts.splice(this.alerts.indexOf(alert), 1);
  }
}

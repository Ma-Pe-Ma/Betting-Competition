import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Component, ChangeDetectionStrategy } from '@angular/core';
import { NgbAlertModule } from '@ng-bootstrap/ng-bootstrap';
import { paths } from '../../../paths';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-team-data',
  imports: [NgbAlertModule],
  changeDetection: ChangeDetectionStrategy.Eager,
  templateUrl: './team-data.html'
})
export class TeamData {
  // file uploads and downloads are not available in the static demo
  readonly demo = environment.demo;

  fileMap = new Map<string, File | null>([
    ['team', null],
    ['translation', null]
  ]);

  alerts: Alert[] = []

  constructor(private http: HttpClient) {}

  onFileSelected(fileId: string, event: any) {
    this.fileMap.set(fileId, event.target.files[0]);
  }

  uploadFiles() {
    if (!this.fileMap.get('team')) {
      this.alerts.push({message: $localize`:@@noTeam:No team file selected!`, type: 'danger'} as Alert); 
      return;
    } 

    if (!this.fileMap.get('translation')) {
      this.alerts.push({message: $localize`:@@noTranslation:No translation file selected!`, type: 'danger'} as Alert); 
      return;
    } 

    const formData = new FormData();
    formData.append('team', this.fileMap.get('team')!);
    formData.append('translation', this.fileMap.get('translation')!);

    let path = paths.admin.teamData;
    this.http.post(path, formData, {responseType: 'text'})
    .subscribe({
      next: (message: string) => {
        this.alerts.push({type: 'success', message: message})
      },
      error: (err: HttpErrorResponse) => {
        this.alerts.push({
          message: $localize`:@@uploadError:Unknown error: ` + err.error,
          type: 'danger'
        });
      }
    });
  }
  
  close(alert: Alert) {
    this.alerts.splice(this.alerts.indexOf(alert), 1);
  }
}

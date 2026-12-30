import { Component, ChangeDetectionStrategy } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DayNamePipe } from '../../../pipes/day-name-pipe';
import { MatchModal } from '../../modals/match-modal/match-modal';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';
import { paths } from '../../../paths';

@Component({
  selector: 'app-admin-match',
  imports: [DecimalPipe, DayNamePipe],
  templateUrl: './admin-match.html',
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrl: './admin-match.scss'
})
export class AdminMatch {
  days: Day[] = [];

  constructor(private http: HttpClient, private modalService: NgbModal) {
    this.fetchMatches();
  }

  fetchMatches() {
    let adminMatchPath = paths.admin.match.list;

    this.http.get<Day[]>(adminMatchPath)
      .subscribe({
        next: (days: Day[]) => {
          this.days = days;
        },
        error: (err: HttpErrorResponse) => {
          console.error('Error fetching matches:', err);
        }
      });
  }

  modifyMatch(matchID: number) {
    const modalRef = this.modalService.open(MatchModal);
    let matchModal: MatchModal = modalRef.componentInstance;
    matchModal.admin = true;
    matchModal.fetchMatchData(matchID);

    matchModal.betPosted.subscribe((posted: boolean) => {
      this.fetchMatches();
    });
  }

  fetchFromFixture() {
    let updateMatchPath = paths.admin.match.update;

    this.http.get(updateMatchPath, {responseType: 'text'})
      .subscribe({
        next: (message: string) => {
          console.log('Successfully updated matches:', message);
          this.fetchMatches();
        },
        error: (err: HttpErrorResponse) => {
          console.error('Error updating matches:', err.error);
        }
      });
  }
}

from django import forms
from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from decimal import Decimal
from django.forms import ModelForm, ValidationError

from .models import User, Listing, Category, Bid, Comment

def index(request):
    return render(request, "auctions/index.html", {
         "listing": Listing.objects.filter(active_status=True)
    })


def login_view(request):
    if request.method == "POST":

        # Attempt to sign user in
        username = request.POST["username"]
        password = request.POST["password"]
        user = authenticate(request, username=username, password=password)

        # Check if authentication successful
        if user is not None:
            login(request, user)
            return HttpResponseRedirect(reverse("index"))
        else:
            return render(request, "auctions/login.html", {
                "message": "Invalid username and/or password."
            })
    else:
        return render(request, "auctions/login.html")


def logout_view(request):
    logout(request)
    return HttpResponseRedirect(reverse("index"))


def register(request):
    if request.method == "POST":
        username = request.POST["username"]
        email = request.POST["email"]

        # Ensure password matches confirmation
        password = request.POST["password"]
        confirmation = request.POST["confirmation"]
        if password != confirmation:
            return render(request, "auctions/register.html", {
                "message": "Passwords must match."
            })

        # Attempt to create new user
        try:
            user = User.objects.create_user(username, email, password)
            user.save()
        except IntegrityError:
            return render(request, "auctions/register.html", {
                "message": "Username already taken."
            })
        login(request, user)
        return HttpResponseRedirect(reverse("index"))
    else:
        return render(request, "auctions/register.html")

def categories(request):
        return render(request, "auctions/categories.html", {
             "categories": Category.objects.all()
        })

def category_listings(request, category_name):
     category = get_object_or_404(Category, name=category_name)

     listings = Listing.objects.filter(active_status=True, category=category)

     return render(request, "auctions/category_page.html", {
          "category_name": category_name,
          "listings": listings
     })

@login_required
def pickone(request, listing_id):
     pickone = get_object_or_404(Listing, pk=listing_id)

     winning_bid = Bid.objects.filter(listing=pickone).order_by('-bid_amount').first()
     is_highest_bidder = False

     if winning_bid:
          is_highest_bidder = winning_bid is not None and winning_bid.bidder == request.user

     comment_form = Comments()

     return render(request, "auctions/pickone.html", {
          "pickone": pickone,
          "comment_form": comment_form,
          "winning_bid": winning_bid,
          "is_highest_bidder": is_highest_bidder
     })

@login_required
def bid(request, listing_id):
     if request.method == "POST":
          listing = get_object_or_404(Listing, pk=listing_id)
          if not request.user.is_authenticated:
               messages.error(request, "You must be logged in to bid.")
               return HttpResponseRedirect(reverse("login"))

          else:
               try:
                  new_bid_amount = Decimal(request.POST.get("bid_amount"))
               except(ValueError, TypeError):
                  messages.error(request, "Please enter a valid number for your bid.")
                  return HttpResponseRedirect(reverse("pickone", args=(listing.id,)))

               min_bid_amount = listing.current_price + Decimal('0.01')

               if new_bid_amount >= min_bid_amount:
                  listing.current_price = new_bid_amount
                  listing.save()
                  Bid.objects.create(
                       bid_amount=new_bid_amount,
                       listing=listing,
                       bidder=request.user
                  )
                  messages.success(request, f"Bid of ${new_bid_amount:.2f} placed successfully!")

               else:
                    messages.error(request, f"Bid must be higher than the current price (${listing.current_price:.2f}).")


          return HttpResponseRedirect(reverse("pickone", args=(listing_id,)))

class ListingForm(ModelForm):
     new_category_name = forms.CharField(
         max_length=64,
         required=False,
         label="New Category Name"
     )
     class Meta:
          model = Listing
          fields = ['title', 'description', 'starting_price', 'photo', 'category']
          widgets = {
               'description': forms.Textarea(attrs={
                    'rows': 10,
                    'cols': 50
                    }),
          }

     def __init__(self, *args, **kwargs):
          super().__init__(*args, **kwargs)

          category_choices = self.fields['category'].choices

          category_choices = list(category_choices)[1:]

          initial_label = [('', '--------- Select a Category ---------')]

          new_option = [('NEW_CAT', '--- Add a New Category ---')]

          self.fields['category'].choices = initial_label + category_choices + new_option

     def clean(self):
          cleaned_data = super().clean()

          select_category_obj = cleaned_data.get("category")
          new_category_name = cleaned_data.get("new_category_name")

          raw_category_value = self.data.get("category")
          is_add_new_selected = (raw_category_value == 'NEW_CAT')
          is_new_name_provided = bool(new_category_name and new_category_name.strip())

          if is_add_new_selected and not is_new_name_provided:
               raise ValidationError("Please provide a name for the new category.")

          if select_category_obj and is_new_name_provided:
               raise ValidationError("Please either select an existing category OR enter a new one, but not both.")

          if is_add_new_selected and 'category' in self._errors:
               del self._errors['category']

          if select_category_obj is None and not is_add_new_selected and not is_new_name_provided:
               raise ValidationError("You must select or create a category.")

          if is_add_new_selected:
               cleaned_data['category'] = None

          return cleaned_data

@login_required
def create_listing(request):
        if request.method == "POST":
             form = ListingForm(request.POST)
             if form.is_valid():

                  new_category_name = form.cleaned_data.get("new_category_name")
                  listing = form.save(commit=False)

                  if new_category_name:
                       normalized_name = new_category_name.strip().title()

                       category_obj, created = Category.objects.get_or_create(
                            name=normalized_name
                       )
                       listing.category = category_obj

                  listing.creator = request.user
                  listing.current_price = form.cleaned_data['starting_price']
                  listing.active_status = True
                  listing.save()

                  return HttpResponseRedirect(reverse("index"))
             else:
            # Renders form with existing validation errors
                pass

        else:
             form = ListingForm()

        return render(request, "auctions/create_listing.html", {
             "form": form
        })

def active_listings(request):
     listing = request.Listing.filter(end_time__gt=current_time)

     return render(request, "auctions/listing.html", {
          "listing": listing
     })


@login_required
def watchlist(request):
          listing = request.user.watchlist.all()

          return render(request, "auctions/watchlist.html", {
               "listing": listing
          })

@login_required
def toggle_watchlist(request, listing_id):
     if request.method == "POST":
             listing = get_object_or_404(Listing, pk=listing_id)

             if listing in request.user.watchlist.all():
                   request.user.watchlist.remove(listing)
                   messages.success(request, f"{listing.title} removed from Watchlist.")

             else:
                   request.user.watchlist.add(listing)
                   messages.success(request, f"{listing.title} added to Watchlis.")

             return HttpResponseRedirect(reverse("watchlist"))

     return HttpResponseRedirect(reverse("watchlist"))

class Comments(ModelForm):
     class Meta:
          model = Comment
          fields = ['comment']
          widgets = {
               'comment': forms.Textarea(attrs={
                    'rows': 4,
                    'cols': 40,
                    'style': 'comment-textarea-style',
                    'placeholder': 'Comment here...'
                    }),
          }

@login_required
def add_comment(request, listing_id):
     listing_object = get_object_or_404(Listing, pk=listing_id)
     if request.method == "POST":
          comments = Comments(request.POST)
          if comments.is_valid():
               new_comment = comments.save(commit=False)
               new_comment.author = request.user
               new_comment.listing = listing_object
               new_comment.save()

               return redirect('pickone', listing_id=listing_id)
          else:
               pickone = get_object_or_404(Listing, pk=listing_id)
               return render(request, "auctions/pickone.html", {
                    "comment_form": comments,
                    "pickone": pickone
               })
     else:
          pickone = get_object_or_404(Listing, pk=listing_id)
          comments = Comments()
          return render(request, "auctions/pickone.html", {
               "comment_form": comments,
               "pickone": pickone
          })


@login_required
def close_auction(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)

    if request.user == listing.creator:
        winning_bid = Bid.objects.filter(listing=listing).order_by('-bid_amount').first()
        listing.active_status = False # This was the old typo line

        if winning_bid:
            listing.winner = winning_bid.bidder
            # LINE 311 IS NEAR HERE:
            listing.save() # Ensure this line is clean
            messages.success(request, f"Auction successfully closed! The final bid of ${winning_bid.bid_amount} was won by {listing.winner.username}.")

        else:
            listing.winner = None
            listing.save() # Ensure this line is also clean
            messages.info(request, f"Auction closed successfully! No bids were placed on '{listing.title}'.")

        return redirect('pickone', listing_id=listing_id)

    else:
        messages.error(request, "You do not have permission to close this auction.")
        return redirect('pickone', listing_id=listing_id)

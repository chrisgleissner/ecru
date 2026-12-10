// Server selection for the online search, and the search window that shows it.
// Included by assembly_search.h after class AssemblySearch.
#ifndef CUSTOM_SEARCH_UI_H_
#define CUSTOM_SEARCH_UI_H_

#include "ids.h"

// Applies the configured server before a search window opens.
void custom_prepare_search(UserInterface *ui);

#define CUSTOM_SEARCH_FORM_HELP "C= A:       Switch archive server\n"

// AssemblySearch with a server shortcut on the query form and a server footer.
class CustomAssemblySearch: public AssemblySearch
{
    void set_server_footer(void);
public:
    CustomAssemblySearch(UserInterface *ui, Browsable *root);
    virtual ~CustomAssemblySearch();
    void init(Screen *screen, Keyboard *k);
    int handle_key(int c);
};

#endif /* CUSTOM_SEARCH_UI_H_ */

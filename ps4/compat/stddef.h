// Jet2 PS4: OpenOrbis offsetof compatibility.

#include_next <stddef.h>

#ifdef offsetof
#undef offsetof
#define offsetof(type, member) __builtin_offsetof(type, member)
#endif

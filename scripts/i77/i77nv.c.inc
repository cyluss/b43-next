/* #77: test NVRAM values from the kernel command line, i77nv=key=value,key=value.
 * Inserted before nvram_get() of the stub so that a run can give wl.ko board
 * values without a rebuild. Values are test inputs, never vendor values. */
#include <linux/init.h>
#include <linux/string.h>
static char i77nv_buf[512];
static char *i77nv_key[32], *i77nv_val[32];
static int i77nv_count;
static int __init i77nv_setup(char *s)
{
	char *p, *e;
	strlcpy(i77nv_buf, s, sizeof(i77nv_buf));
	p = i77nv_buf;
	while (p && *p && i77nv_count < 32) {
		char *next = strchr(p, ',');
		if (next)
			*next++ = '\0';
		e = strchr(p, '=');
		if (e) {
			*e = '\0';
			i77nv_key[i77nv_count] = p;
			i77nv_val[i77nv_count] = e + 1;
			i77nv_count++;
		}
		p = next;
	}
	return 1;
}
__setup("i77nv=", i77nv_setup);
static char *i77nv_lookup(const char *name)
{
	int i;
	for (i = 0; name && i < i77nv_count; i++)
		if (!strcmp(name, i77nv_key[i]))
			return i77nv_val[i];
	return NULL;
}
